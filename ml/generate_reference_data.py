"""Generate a clearly labeled synthetic demonstration reference skill dataset.

NOTE: These records are synthetic demonstration profiles prepared by the developer
for initial unsupervised K-Means clustering, testing, and visualization.
They are NOT real candidate records.
"""

from pathlib import Path
import numpy as np
import pandas as pd
from data.skills_catalog import CORE_ML_FEATURES


def generate_reference_dataset(output_path: str | Path | None = None, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    # Distinct underlying skill archetypes (unlabeled during K-Means training!)
    # Feature order: Java, Python, JavaScript, HTML, CSS, React, SQL, Node.js
    profiles = [
        # Group 1: Frontend-oriented (40 synthetic demo profiles)
        (40, [32, 34, 84, 88, 86, 82, 42, 40], [10, 10, 8, 7, 8, 9, 11, 12]),
        # Group 2: Java & SQL Backend-oriented (40 synthetic demo profiles)
        (40, [86, 40, 38, 42, 36, 30, 84, 34], [8, 12, 11, 11, 10, 10, 8, 11]),
        # Group 3: Python & SQL Data/Backend-oriented (40 synthetic demo profiles)
        (40, [38, 88, 42, 44, 38, 32, 82, 36], [11, 8, 10, 11, 10, 10, 9, 12]),
        # Group 4: Full-Stack JS-oriented (40 synthetic demo profiles)
        (40, [48, 46, 86, 80, 76, 78, 72, 84], [12, 12, 8, 9, 10, 9, 10, 8]),
    ]

    rows = []
    idx = 1
    for count, means, stds in profiles:
        samples = rng.normal(loc=means, scale=stds, size=(count, len(CORE_ML_FEATURES)))
        samples = np.clip(np.round(samples, 1), 0, 100)
        for sample in samples:
            row = {
                "record_id": f"DEMO_{idx:03d}",
                "data_source": "synthetic_demo",
            }
            for col, val in zip(CORE_ML_FEATURES, sample):
                row[col] = float(val)
            rows.append(row)
            idx += 1

    df = pd.DataFrame(rows)
    # Shuffle deterministically
    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    # Introduce a tiny realistic fraction of missing (unassessed) cells (~3%)
    # to verify transparent missing-value imputation without silently treating them as 0.
    for col in CORE_ML_FEATURES:
        missing_idx = rng.choice(df.index, size=4, replace=False)
        df.loc[missing_idx, col] = np.nan

    if output_path is None:
        output_path = Path(__file__).resolve().parent / "reference_skill_dataset.csv"
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return df


if __name__ == "__main__":
    out_df = generate_reference_dataset()
    print(f"Generated {len(out_df)} synthetic_demo records with columns: {list(out_df.columns)}")
