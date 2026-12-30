"""Unsupervised K-Means clustering pipeline with dynamic centroid analysis and Joblib persistence."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA

from data.skills_catalog import CORE_ML_FEATURES
from ml.cluster_evaluation import evaluate_k_range
from ml.preprocessing import IMPUTATION_STRATEGY, preprocess_skill_dataframe
from ml.visualization import generate_all_charts

DEFAULT_ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
DEFAULT_REFERENCE_CSV = Path(__file__).resolve().parent / "reference_skill_dataset.csv"
DEFAULT_CHARTS_DIR = Path(__file__).resolve().parent.parent / "static" / "images" / "charts"


def _derive_cluster_description(
    cluster_id: int,
    centroid_scores: dict[str, float],
    overall_means: dict[str, float],
) -> dict[str, Any]:
    """Dynamically describe a cluster strictly from its actual centroid values.

    Never hardcodes cluster numbers (e.g. never assumes Cluster 0 == Backend).
    """
    # Sort skills by centroid score descending
    ranked = sorted(centroid_scores.items(), key=lambda kv: kv[1], reverse=True)
    # Also compute lift above dataset mean for more accurate orientation naming
    lifts = {s: centroid_scores[s] - overall_means.get(s, 50.0) for s in centroid_scores}
    top_skills = [{"skill": s, "score": round(v, 1)} for s, v in ranked[:3]]
    weak_skills = [{"skill": s, "score": round(v, 1)} for s, v in ranked[-3:][::-1]]

    strong_names = [s for s, v in ranked if v >= 68.0]
    positive_lift_names = [s for s, l in sorted(lifts.items(), key=lambda kv: kv[1], reverse=True) if l >= 8.0]

    # Build objective descriptive label from actual high-scoring skills
    dominant = set(strong_names or [ranked[0][0], ranked[1][0]])
    frontend_set = {"HTML", "CSS", "React", "JavaScript"}
    fullstack_set = {"React", "Node.js", "JavaScript", "SQL"}

    if len(dominant & fullstack_set) >= 3 and centroid_scores.get("Node.js", 0) >= 65 and centroid_scores.get("React", 0) >= 65:
        orientation = "Full-Stack JavaScript Profile"
    elif len(dominant & frontend_set) >= 3 and centroid_scores.get("Java", 0) < 60 and centroid_scores.get("Python", 0) < 60:
        orientation = "Frontend-Oriented Profile"
    elif centroid_scores.get("Java", 0) >= 68 and centroid_scores.get("SQL", 0) >= 65:
        orientation = "Java & SQL Backend-Oriented Profile"
    elif centroid_scores.get("Python", 0) >= 68 and centroid_scores.get("SQL", 0) >= 65:
        orientation = "Python & Data/Backend-Oriented Profile"
    elif positive_lift_names:
        orientation = f"{' / '.join(positive_lift_names[:2])}-Focused Profile"
    else:
        orientation = f"{ranked[0][0]} & {ranked[1][0]} Balanced Profile"

    top_str = ", ".join(f"{item['skill']} ({item['score']:.0f}%)" for item in top_skills)
    weak_str = ", ".join(f"{item['skill']} ({item['score']:.0f}%)" for item in weak_skills[:2])
    description = (
        f"Centroid analysis indicates stronger proficiency in {top_str}, "
        f"with relatively lower average scores in {weak_str}."
    )

    return {
        "cluster_id": int(cluster_id),
        "label": orientation,
        "description": description,
        "centroid": {k: round(float(v), 2) for k, v in centroid_scores.items()},
        "top_skills": top_skills,
        "weak_skills": weak_skills,
    }


def load_reference_dataset(path: str | Path | None = None) -> pd.DataFrame:
    csv_path = Path(path) if path else DEFAULT_REFERENCE_CSV
    if not csv_path.exists():
        from ml.generate_reference_data import generate_reference_dataset

        return generate_reference_dataset(csv_path)
    df = pd.read_csv(csv_path)
    if "data_source" not in df.columns:
        df["data_source"] = "synthetic_demo"
    return df


def train_kmeans_pipeline(
    df: pd.DataFrame,
    feature_columns: list[str] | None = None,
    k_min: int = 2,
    k_max: int = 7,
    min_records: int = 10,
    min_assessed_features: int = 2,
    artifacts_dir: str | Path | None = None,
    charts_dir: str | Path | None = None,
    save_artifacts: bool = True,
    random_state: int = 42,
) -> dict[str, Any]:
    """Run full preprocessing -> Elbow/Silhouette K selection -> K-Means -> centroid analysis -> persistence."""
    cols = feature_columns or list(CORE_ML_FEATURES)
    if df is None or len(df) < min_records:
        raise ValueError(
            f"Insufficient skill profiles for K-Means training: need at least {min_records} records, "
            f"got {0 if df is None else len(df)}."
        )

    prep = preprocess_skill_dataframe(
        df=df,
        feature_columns=cols,
        min_assessed_features=min_assessed_features,
        imputation_strategy=IMPUTATION_STRATEGY,
    )

    if prep.X_scaled.shape[0] < min_records:
        raise ValueError(
            f"Insufficient valid records after preprocessing: need at least {min_records}, "
            f"got {prep.X_scaled.shape[0]}."
        )

    evaluation = evaluate_k_range(
        prep.X_scaled, k_min=k_min, k_max=k_max, random_state=random_state, n_init=10
    )
    selected_k = evaluation["selected_k"]

    model = KMeans(n_clusters=selected_k, random_state=random_state, n_init=10)
    labels = model.fit_predict(prep.X_scaled)

    # Convert centroids back to original 0-100 scale for human interpretation
    centroids_original = prep.scaler.inverse_transform(model.cluster_centers_)
    overall_means = {col: float(prep.X_imputed[col].mean()) for col in cols}

    cluster_summaries = []
    for cid in range(selected_k):
        centroid_map = {col: float(np.clip(centroids_original[cid, idx], 0.0, 100.0)) for idx, col in enumerate(cols)}
        summary = _derive_cluster_description(cid, centroid_map, overall_means)
        summary["member_count"] = int((labels == cid).sum())
        cluster_summaries.append(summary)

    # Optional 2D PCA strictly for visualization (clearly labeled as PCA in UI & plots)
    n_components = min(2, len(cols), prep.X_scaled.shape[0])
    pca = PCA(n_components=n_components, random_state=random_state)
    coords_2d = pca.fit_transform(prep.X_scaled)
    centroids_2d = pca.transform(model.cluster_centers_)
    explained_var = [round(float(v) * 100, 1) for v in pca.explained_variance_ratio_]

    # Count synthetic vs real records
    n_ref = 0
    n_real = 0
    if "data_source" in prep.metadata.columns:
        n_ref = int((prep.metadata["data_source"] == "synthetic_demo").sum())
        n_real = int((prep.metadata["data_source"] == "real_candidate").sum())
    else:
        n_ref = int(len(prep.X_imputed))

    model_version = datetime.now(timezone.utc).strftime("km-%Y%m%d-%H%M%S")

    # Compact PCA scatter points for interactive Chart.js visualization (anonymized, no PII)
    pca_points = []
    for i in range(len(labels)):
        source_label = (
            str(prep.metadata.iloc[i]["data_source"])
            if "data_source" in prep.metadata.columns
            else "synthetic_demo"
        )
        pca_points.append(
            {
                "x": round(float(coords_2d[i, 0]), 3),
                "y": round(float(coords_2d[i, 1]), 3) if n_components > 1 else 0.0,
                "cluster_id": int(labels[i]),
                "source": source_label,
            }
        )

    metadata = {
        "model_version": model_version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "n_clusters": int(selected_k),
        "n_total_records": int(len(labels)),
        "n_reference_records": n_ref,
        "n_real_records": n_real,
        "dropped_rows": prep.dropped_rows,
        "missing_cell_count": prep.missing_cell_count,
        "imputation_strategy": prep.imputation_strategy,
        "imputation_values": prep.imputation_values,
        "feature_columns": cols,
        "inertia": round(float(model.inertia_), 4),
        "silhouette_score": evaluation["selected_silhouette_score"],
        "evaluation": evaluation,
        "cluster_summaries": cluster_summaries,
        "pca_explained_variance_pct": explained_var,
        "pca_centroids": [
            {
                "cluster_id": int(cid),
                "x": round(float(centroids_2d[cid, 0]), 3),
                "y": round(float(centroids_2d[cid, 1]), 3) if n_components > 1 else 0.0,
            }
            for cid in range(selected_k)
        ],
        "pca_points": pca_points,
    }

    if save_artifacts:
        art_dir = Path(artifacts_dir) if artifacts_dir else DEFAULT_ARTIFACTS_DIR
        art_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, art_dir / "kmeans_model.joblib")
        joblib.dump(prep.scaler, art_dir / "scaler.joblib")
        joblib.dump(pca, art_dir / "pca.joblib")
        (art_dir / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        c_dir = Path(charts_dir) if charts_dir else DEFAULT_CHARTS_DIR
        generate_all_charts(
            metadata=metadata,
            coords_2d=coords_2d,
            centroids_2d=centroids_2d,
            labels=labels,
            output_dir=c_dir,
        )

    return {
        "model": model,
        "scaler": prep.scaler,
        "pca": pca,
        "metadata": metadata,
        "labels": labels,
    }


def load_artifacts(artifacts_dir: str | Path | None = None) -> dict[str, Any] | None:
    art_dir = Path(artifacts_dir) if artifacts_dir else DEFAULT_ARTIFACTS_DIR
    model_path = art_dir / "kmeans_model.joblib"
    scaler_path = art_dir / "scaler.joblib"
    pca_path = art_dir / "pca.joblib"
    meta_path = art_dir / "model_metadata.json"

    if not (model_path.exists() and scaler_path.exists() and meta_path.exists()):
        return None

    return {
        "model": joblib.load(model_path),
        "scaler": joblib.load(scaler_path),
        "pca": joblib.load(pca_path) if pca_path.exists() else None,
        "metadata": json.loads(meta_path.read_text(encoding="utf-8")),
    }
