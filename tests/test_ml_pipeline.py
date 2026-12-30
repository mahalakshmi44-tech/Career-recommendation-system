import numpy as np
import pandas as pd
import pytest

from data.skills_catalog import CORE_ML_FEATURES
from ml.cluster_assignment import assign_candidate_cluster
from ml.cluster_evaluation import evaluate_k_range
from ml.clustering import train_kmeans_pipeline
from ml.generate_reference_data import generate_reference_dataset
from ml.preprocessing import preprocess_skill_dataframe, transform_candidate_vector


def test_preprocessing_missing_values_and_invalid_scores():
    df = pd.DataFrame([
        {"record_id": "R1", "Java": 80, "Python": 30, "SQL": np.nan, "React": 20},
        {"record_id": "R2", "Java": 0, "Python": 90, "SQL": 85, "React": 15},      # genuine 0.0 score!
        {"record_id": "R3", "Java": 120, "Python": 50, "SQL": 60, "React": 50},   # invalid (>100), dropped
        {"record_id": "R4", "Java": -5, "Python": 50, "SQL": 60, "React": 50},    # invalid (<0), dropped
        {"record_id": "R5", "Java": 70, "Python": np.nan, "SQL": np.nan, "React": np.nan},  # <2 assessed, dropped
        {"record_id": "R6", "Java": 20, "Python": 85, "SQL": 80, "React": 25},
    ])
    prep = preprocess_skill_dataframe(df, ["Java", "Python", "SQL", "React"], min_assessed_features=2)
    assert prep.dropped_rows == 3
    assert prep.missing_cell_count == 1
    assert prep.X_raw_valid.loc[1, "Java"] == 0.0  # genuine 0 preserved
    assert pd.isna(prep.X_raw_valid.loc[0, "SQL"])  # missing distinct from 0 in raw frame
    assert not np.isnan(prep.X_scaled).any()
    # Scaled matrix has approx zero mean across columns
    assert np.allclose(prep.X_scaled.mean(axis=0), 0.0, atol=1e-6)
    # Imputed median for SQL is median(85, 80) = 82.5
    assert prep.imputation_values["SQL"] == 82.5


def test_kmeans_training_evaluation_and_assignment(tmp_path):
    df = generate_reference_dataset(tmp_path / "ref.csv", seed=123)
    res = train_kmeans_pipeline(
        df=df,
        feature_columns=CORE_ML_FEATURES,
        k_min=2,
        k_max=6,
        min_records=10,
        artifacts_dir=tmp_path / "art",
        charts_dir=tmp_path / "charts",
        save_artifacts=True,
    )
    meta = res["metadata"]
    assert meta["n_clusters"] >= 2
    assert meta["n_clusters"] <= 6
    assert meta["n_reference_records"] == len(df)
    assert meta["silhouette_score"] > 0.25
    assert (tmp_path / "art" / "kmeans_model.joblib").exists()
    assert (tmp_path / "art" / "scaler.joblib").exists()
    assert (tmp_path / "charts" / "elbow_silhouette.png").exists()
    assert (tmp_path / "charts" / "pca_clusters.png").exists()
    assert (tmp_path / "charts" / "centroid_heatmap.png").exists()

    # Verify centroid labels are dynamic & descriptive
    for s in meta["cluster_summaries"]:
        assert s["member_count"] > 0
        assert len(s["top_skills"]) == 3

    # Assign a strong Frontend candidate vs strong Java/SQL candidate
    fe_assign = assign_candidate_cluster(
        {"Java": 25, "Python": 30, "JavaScript": 90, "HTML": 95, "CSS": 90, "React": 90, "SQL": 35, "Node.js": 35},
        artifacts_dir=tmp_path / "art",
    )
    be_assign = assign_candidate_cluster(
        {"Java": 92, "Python": 35, "JavaScript": 30, "HTML": 35, "CSS": 30, "React": 25, "SQL": 90, "Node.js": 25},
        artifacts_dir=tmp_path / "art",
    )
    assert fe_assign["assigned"] is True
    assert be_assign["assigned"] is True
    assert fe_assign["cluster_id"] != be_assign["cluster_id"]

    # Too few assessed skills should refuse cluster assignment
    sparse_assign = assign_candidate_cluster(
        {"Java": 80, "Python": None, "JavaScript": None, "HTML": None, "CSS": None, "React": None, "SQL": None, "Node.js": None},
        artifacts_dir=tmp_path / "art",
        min_assessed_skills=2,
    )
    assert sparse_assign["assigned"] is False
    assert "at least 2" in sparse_assign["reason"].lower()


def test_small_dataset_raises_clear_error(tmp_path):
    tiny = pd.DataFrame([
        {"Java": 80, "Python": 20},
        {"Java": 20, "Python": 80},
    ])
    with pytest.raises(ValueError, match="Insufficient skill profiles"):
        train_kmeans_pipeline(tiny, feature_columns=["Java", "Python"], min_records=10, save_artifacts=False)


def test_evaluate_k_range_too_small():
    X = np.array([[0.0, 1.0], [1.0, 0.0], [0.5, 0.5]])
    with pytest.raises(ValueError, match="At least 4"):
        evaluate_k_range(X)


def test_transform_candidate_vector_flags_invalid_and_missing(tmp_path):
    df = generate_reference_dataset(tmp_path / "ref2.csv", seed=7)
    prep = preprocess_skill_dataframe(df, CORE_ML_FEATURES)
    vec, assessed, imputed, invalid = transform_candidate_vector(
        {"Java": 0.0, "Python": None, "SQL": 150.0, "React": 80.0},
        CORE_ML_FEATURES,
        prep.imputation_values,
        prep.scaler,
    )
    assert vec.shape == (1, len(CORE_ML_FEATURES))
    assert "Java" in assessed  # genuine 0.0 is assessed!
    assert "React" in assessed
    assert "Python" in imputed
    assert "SQL" in invalid
    assert "SQL" in imputed
