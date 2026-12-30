"""Elbow Method and Silhouette Score evaluation for choosing K dynamically."""

from __future__ import annotations

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score


def _find_elbow_k(k_values: list[int], inertias: list[float]) -> int:
    """Find the elbow knee using maximum perpendicular distance to the endpoint secant line."""
    if len(k_values) < 3:
        return k_values[0]
    x = np.array(k_values, dtype=float)
    y = np.array(inertias, dtype=float)
    # Normalize to [0, 1] so x and inertia contribute on the same scale
    x_norm = (x - x[0]) / max(x[-1] - x[0], 1e-9)
    y_span = y[0] - y[-1]
    if abs(y_span) < 1e-9:
        return k_values[0]
    y_norm = (y - y[-1]) / y_span
    p1 = np.array([x_norm[0], y_norm[0]])
    p2 = np.array([x_norm[-1], y_norm[-1]])
    line_vec = p2 - p1
    line_len = np.linalg.norm(line_vec)
    distances = []
    for i in range(len(k_values)):
        diff = p1 - np.array([x_norm[i], y_norm[i]])
        cross_2d = line_vec[0] * diff[1] - line_vec[1] * diff[0]
        distances.append(float(abs(cross_2d) / line_len))
    return int(k_values[int(np.argmax(distances))])


def evaluate_k_range(
    X_scaled: np.ndarray,
    k_min: int = 2,
    k_max: int = 8,
    random_state: int = 42,
    n_init: int = 10,
) -> dict:
    """Evaluate candidate K values using BOTH Elbow Method (WCSS) and Silhouette Score."""
    n_samples = X_scaled.shape[0]
    if n_samples < 4:
        raise ValueError(
            f"At least 4 valid candidate profiles are required to evaluate K-Means clusters (got {n_samples})."
        )

    unique_rows = np.unique(np.round(X_scaled, decimals=6), axis=0).shape[0]
    if unique_rows < 3:
        raise ValueError(
            f"Dataset has too few distinct skill profiles ({unique_rows}) for meaningful clustering."
        )

    effective_max = min(k_max, n_samples - 1, unique_rows - 1)
    effective_min = max(2, min(k_min, effective_max))
    k_values = list(range(effective_min, effective_max + 1))

    inertias = []
    silhouettes = []
    best_sil_k = k_values[0]
    best_sil = -1.0

    for k in k_values:
        model = KMeans(n_clusters=k, random_state=random_state, n_init=n_init)
        labels = model.fit_predict(X_scaled)
        inertia = float(model.inertia_)
        inertias.append(round(inertia, 4))

        if len(set(labels)) > 1:
            sil = float(silhouette_score(X_scaled, labels))
        else:
            sil = -1.0
        silhouettes.append(round(sil, 4))

        if sil > best_sil:
            best_sil = sil
            best_sil_k = k

    elbow_k = _find_elbow_k(k_values, inertias)
    elbow_idx = k_values.index(elbow_k)
    elbow_sil = silhouettes[elbow_idx]

    # Prefer the Elbow knee when its silhouette score is also strong (within 0.05 of peak)
    if elbow_sil >= 0.35 and (best_sil - elbow_sil) <= 0.05:
        selected_k = elbow_k
        selected_sil = elbow_sil
        method = "elbow_knee_confirmed_by_silhouette"
    else:
        selected_k = best_sil_k
        selected_sil = best_sil
        method = "highest_silhouette_score"

    return {
        "k_values": k_values,
        "inertias": inertias,
        "silhouette_scores": silhouettes,
        "elbow_k": int(elbow_k),
        "best_silhouette_k": int(best_sil_k),
        "best_silhouette_score": round(float(best_sil), 4),
        "selected_k": int(selected_k),
        "selected_silhouette_score": round(float(selected_sil), 4),
        "selection_method": method,
    }
