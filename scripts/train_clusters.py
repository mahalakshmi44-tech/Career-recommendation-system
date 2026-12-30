"""Developer script: train/retrain K-Means clustering on reference + valid real candidate profiles.

Usage:
    python scripts/train_clusters.py
"""

import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from data.skills_catalog import CORE_ML_FEATURES  # noqa: E402
from database import db  # noqa: E402
from models import CandidateSkill, ClusterTrainingHistory, User  # noqa: E402
from ml.clustering import load_reference_dataset, train_kmeans_pipeline  # noqa: E402


def collect_real_candidate_profiles() -> pd.DataFrame:
    """Export anonymized numerical skill profiles for real candidates (NO PII)."""
    rows = []
    users = User.query.all()
    for user in users:
        row = {"record_id": f"REAL_{user.id}", "data_source": "real_candidate"}
        for col in CORE_ML_FEATURES:
            row[col] = None
        assessed = 0
        for cs in CandidateSkill.query.filter_by(user_id=user.id).all():
            if cs.skill.name in CORE_ML_FEATURES and cs.latest_score is not None:
                row[cs.skill.name] = float(cs.latest_score)
                assessed += 1
        if assessed >= 2:
            rows.append(row)
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=["record_id", "data_source"] + CORE_ML_FEATURES)


def run_training_pipeline(app=None) -> dict:
    if app is None:
        from app import create_app

        app = create_app()

    with app.app_context():
        db.create_all()
        ref_df = load_reference_dataset(app.config["REFERENCE_DATASET_PATH"])
        real_df = collect_real_candidate_profiles()
        combined = pd.concat([ref_df, real_df], ignore_index=True)

        result = train_kmeans_pipeline(
            df=combined,
            feature_columns=CORE_ML_FEATURES,
            k_min=2,
            k_max=7,
            min_records=app.config.get("MIN_CLUSTER_RECORDS", 10),
            min_assessed_features=app.config.get("MIN_CANDIDATE_ASSESSED_SKILLS", 2),
            artifacts_dir=app.config["ML_ARTIFACTS_DIR"],
            charts_dir=app.config["STATIC_CHARTS_DIR"],
            save_artifacts=True,
        )
        meta = result["metadata"]

        # Persist clustering version history
        if not ClusterTrainingHistory.query.filter_by(model_version=meta["model_version"]).first():
            db.session.add(
                ClusterTrainingHistory(
                    model_version=meta["model_version"],
                    n_clusters=meta["n_clusters"],
                    n_total_records=meta["n_total_records"],
                    n_reference_records=meta["n_reference_records"],
                    n_real_records=meta["n_real_records"],
                    silhouette_score=meta["silhouette_score"],
                    inertia=meta["inertia"],
                    imputation_strategy=meta["imputation_strategy"],
                    feature_columns_json=meta["feature_columns"],
                    evaluation_metrics_json=meta["evaluation"],
                    cluster_summaries_json=meta["cluster_summaries"],
                )
            )
            db.session.commit()

        print(f"[ML] Trained K-Means model {meta['model_version']}:")
        print(f"     Records: {meta['n_total_records']} (synthetic_demo={meta['n_reference_records']}, real={meta['n_real_records']})")
        print(f"     Selected K={meta['n_clusters']} | Silhouette={meta['silhouette_score']} | Inertia={meta['inertia']}")
        for s in meta["cluster_summaries"]:
            print(f"     Cluster {s['cluster_id']}: {s['label']} (n={s['member_count']})")
        return meta


if __name__ == "__main__":
    run_training_pipeline()
