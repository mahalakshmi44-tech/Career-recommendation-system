"""Preprocessing pipeline for candidate numerical skill profiles.

Principles enforced:
- Uses ONLY numerical skill scores (no names, emails, IDs, or personal details).
- Scores must be in [0, 100]; out-of-range values are rejected as invalid.
- Missing (unassessed) scores are explicitly distinguished from real 0.0 scores.
- Transparent imputation strategy ('column_median') is recorded and reused during
  new candidate cluster assignment alongside the fitted StandardScaler.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

IMPUTATION_STRATEGY = "column_median"


@dataclass
class PreprocessedDataset:
    X_scaled: np.ndarray
    X_imputed: pd.DataFrame
    X_raw_valid: pd.DataFrame
    metadata: pd.DataFrame
    feature_columns: list[str]
    scaler: StandardScaler
    imputation_values: dict[str, float]
    imputation_strategy: str
    dropped_rows: int
    missing_cell_count: int


def preprocess_skill_dataframe(
    df: pd.DataFrame,
    feature_columns: Sequence[str],
    min_assessed_features: int = 2,
    imputation_strategy: str = IMPUTATION_STRATEGY,
) -> PreprocessedDataset:
    """Validate, handle missing values transparently, and scale numerical skill features."""
    cols = [c for c in feature_columns]
    if df is None or df.empty:
        raise ValueError("Skill dataset is empty. Cannot run preprocessing.")

    missing_cols = [c for c in cols if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required numerical feature columns: {missing_cols}")

    work = df.copy()
    numeric = work[cols].apply(pd.to_numeric, errors="coerce")

    # Mark rows with out-of-range scores (<0 or >100) as invalid and drop them
    in_range_mask = ((numeric >= 0.0) & (numeric <= 100.0)) | numeric.isna()
    valid_range_rows = in_range_mask.all(axis=1)

    # Require at least min_assessed_features non-null scores per record
    assessed_counts = numeric.notna().sum(axis=1)
    sufficient_mask = assessed_counts >= min_assessed_features

    keep_mask = valid_range_rows & sufficient_mask
    dropped_rows = int((~keep_mask).sum())

    if keep_mask.sum() == 0:
        raise ValueError(
            "No valid candidate skill profiles remain after validation "
            f"(required at least {min_assessed_features} assessed skills in 0-100 range)."
        )

    X_raw_valid = numeric.loc[keep_mask].reset_index(drop=True)
    meta_cols = [c for c in work.columns if c not in cols and c in {"record_id", "data_source"}]
    metadata = work.loc[keep_mask, meta_cols].reset_index(drop=True)

    missing_cell_count = int(X_raw_valid.isna().sum().sum())

    # Transparent missing-value handling: NEVER silently replace unassessed values with 0.
    imputation_values: dict[str, float] = {}
    X_imputed = X_raw_valid.copy()
    for col in cols:
        series = X_imputed[col]
        if series.notna().any():
            fill_val = float(series.median()) if imputation_strategy == "column_median" else float(series.mean())
        else:
            fill_val = 50.0  # neutral midpoint only if entire column has zero observations
        imputation_values[col] = round(fill_val, 3)
        if series.isna().any():
            X_imputed[col] = series.fillna(fill_val)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_imputed[cols].values)

    return PreprocessedDataset(
        X_scaled=X_scaled,
        X_imputed=X_imputed,
        X_raw_valid=X_raw_valid,
        metadata=metadata,
        feature_columns=cols,
        scaler=scaler,
        imputation_values=imputation_values,
        imputation_strategy=imputation_strategy,
        dropped_rows=dropped_rows,
        missing_cell_count=missing_cell_count,
    )


def transform_candidate_vector(
    skill_scores: dict[str, float | None],
    feature_columns: Sequence[str],
    imputation_values: dict[str, float],
    scaler: StandardScaler,
) -> tuple[np.ndarray, list[str], list[str], list[str]]:
    """Transform a single candidate's skill dictionary using the fitted scaler.

    Returns:
        (scaled_vector_2d, assessed_features, imputed_features, invalid_features)
    """
    values = []
    assessed_features = []
    imputed_features = []
    invalid_features = []

    for col in feature_columns:
        raw = skill_scores.get(col)
        if raw is None:
            values.append(float(imputation_values.get(col, 50.0)))
            imputed_features.append(col)
        else:
            try:
                num = float(raw)
            except (TypeError, ValueError):
                invalid_features.append(col)
                values.append(float(imputation_values.get(col, 50.0)))
                imputed_features.append(col)
                continue
            if num < 0.0 or num > 100.0 or np.isnan(num):
                invalid_features.append(col)
                values.append(float(imputation_values.get(col, 50.0)))
                imputed_features.append(col)
            else:
                values.append(num)
                assessed_features.append(col)

    arr = np.array([values], dtype=float)
    scaled = scaler.transform(arr)
    return scaled, assessed_features, imputed_features, invalid_features
