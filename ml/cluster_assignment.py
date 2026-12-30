"""Assign an individual candidate's assessed skill profile to the nearest trained K-Means cluster."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import numpy as np

from ml.clustering import load_artifacts
from ml.preprocessing import transform_candidate_vector


def assign_candidate_cluster(
    skill_scores: dict[str, float | None],
    artifacts_dir: str | Path | None = None,
    min_assessed_skills: int = 2,
) -> dict[str, Any]:
    """Assign a single candidate using the saved StandardScaler and K-Means model.

    Explicitly reports which skills were assessed vs imputed and refuses to invent
    a cluster assignment if too few core skills are assessed or no trained model exists.
    """
    artifacts = load_artifacts(artifacts_dir)
    if artifacts is None:
        return {
            "assigned": False,
            "reason": "Clustering model has not been trained yet. Run scripts/train_clusters.py first.",
        }

    meta = artifacts["metadata"]
    feature_columns = meta["feature_columns"]
    imputation_values = meta["imputation_values"]
    scaler = artifacts["scaler"]
    model = artifacts["model"]
    pca = artifacts.get("pca")

    scaled_vec, assessed_features, imputed_features, invalid_features = transform_candidate_vector(
        skill_scores=skill_scores,
        feature_columns=feature_columns,
        imputation_values=imputation_values,
        scaler=scaler,
    )

    if len(assessed_features) < min_assessed_skills:
        return {
            "assigned": False,
            "reason": (
                f"Assess at least {min_assessed_skills} core skills "
                f"({', '.join(feature_columns)}) to receive a reliable cluster assignment. "
                f"Currently assessed: {len(assessed_features)}."
            ),
            "assessed_features": assessed_features,
            "imputed_features": imputed_features,
        }

    cluster_id = int(model.predict(scaled_vec)[0])
    centroid = model.cluster_centers_[cluster_id]
    distance = float(np.linalg.norm(scaled_vec[0] - centroid))

    summary_map = {s["cluster_id"]: s for s in meta["cluster_summaries"]}
    summary = summary_map.get(cluster_id, {
        "cluster_id": cluster_id,
        "label": f"Cluster {cluster_id}",
        "description": "Cluster summary unavailable.",
        "top_skills": [],
        "weak_skills": [],
    })

    pca_coord = None
    if pca is not None:
        pt = pca.transform(scaled_vec)[0]
        pca_coord = {"x": round(float(pt[0]), 3), "y": round(float(pt[1]), 3) if len(pt) > 1 else 0.0}

    return {
        "assigned": True,
        "model_version": meta["model_version"],
        "cluster_id": cluster_id,
        "cluster_label": summary["label"],
        "cluster_description": summary["description"],
        "distance_to_centroid": round(distance, 4),
        "strongest_skills": summary.get("top_skills", []),
        "weakest_skills": summary.get("weak_skills", []),
        "assessed_features": assessed_features,
        "assessed_features_count": len(assessed_features),
        "imputed_features": imputed_features,
        "invalid_features": invalid_features,
        "pca_coord": pca_coord,
        "imputation_strategy": meta["imputation_strategy"],
    }
