"""Matplotlib visualization generators for K-Means evaluation, PCA 2D scatter, and centroids."""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


PALETTE = ["#2563eb", "#0d9488", "#d97706", "#7c3aed", "#dc2626", "#059669", "#4f46e5"]


def _style_ax(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, linestyle="--", alpha=0.35)


def plot_elbow_silhouette(evaluation: dict, output_path: Path) -> None:
    k_vals = evaluation["k_values"]
    inertias = evaluation["inertias"]
    sils = evaluation["silhouette_scores"]
    best_k = evaluation["selected_k"]

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0), dpi=130)
    fig.patch.set_facecolor("white")

    # Elbow curve
    axes[0].plot(k_vals, inertias, marker="o", linewidth=2.2, color="#2563eb")
    axes[0].axvline(best_k, color="#dc2626", linestyle="--", alpha=0.7, label=f"Selected K={best_k}")
    axes[0].set_title("Elbow Method (Inertia / WCSS)", fontsize=11, fontweight="bold")
    axes[0].set_xlabel("Number of Clusters (K)")
    axes[0].set_ylabel("Inertia (Within-Cluster SSE)")
    axes[0].set_xticks(k_vals)
    axes[0].legend(frameon=False, fontsize=9)
    _style_ax(axes[0])

    # Silhouette curve
    axes[1].plot(k_vals, sils, marker="s", linewidth=2.2, color="#0d9488")
    axes[1].axvline(best_k, color="#dc2626", linestyle="--", alpha=0.7, label=f"Best K={best_k}")
    axes[1].set_title("Silhouette Score by K", fontsize=11, fontweight="bold")
    axes[1].set_xlabel("Number of Clusters (K)")
    axes[1].set_ylabel("Mean Silhouette Score")
    axes[1].set_xticks(k_vals)
    axes[1].legend(frameon=False, fontsize=9)
    _style_ax(axes[1])

    plt.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)


def plot_pca_clusters(
    coords_2d: np.ndarray,
    centroids_2d: np.ndarray,
    labels: np.ndarray,
    metadata: dict,
    output_path: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(7.6, 4.8), dpi=130)
    fig.patch.set_facecolor("white")

    summaries = {s["cluster_id"]: s for s in metadata["cluster_summaries"]}
    for cid in sorted(set(labels)):
        mask = labels == cid
        color = PALETTE[cid % len(PALETTE)]
        label_name = summaries.get(cid, {}).get("label", f"Cluster {cid}")
        y_vals = coords_2d[mask, 1] if coords_2d.shape[1] > 1 else np.zeros(mask.sum())
        ax.scatter(
            coords_2d[mask, 0],
            y_vals,
            c=color,
            s=42,
            alpha=0.75,
            edgecolors="white",
            linewidth=0.5,
            label=f"C{cid}: {label_name} (n={int(mask.sum())})",
        )

    cy_vals = centroids_2d[:, 1] if centroids_2d.shape[1] > 1 else np.zeros(centroids_2d.shape[0])
    ax.scatter(
        centroids_2d[:, 0],
        cy_vals,
        c="#111827",
        marker="X",
        s=150,
        edgecolors="white",
        linewidth=1.2,
        zorder=5,
        label="Centroids",
    )

    ev = metadata.get("pca_explained_variance_pct", [0.0, 0.0])
    ev1 = ev[0] if len(ev) > 0 else 0.0
    ev2 = ev[1] if len(ev) > 1 else 0.0
    ax.set_title("2D PCA Projection of Skill Clusters (Visualization Only)", fontsize=11, fontweight="bold")
    ax.set_xlabel(f"PCA Component 1 ({ev1:.1f}% variance)")
    ax.set_ylabel(f"PCA Component 2 ({ev2:.1f}% variance)")
    ax.legend(loc="best", fontsize=8, frameon=True, facecolor="#f8fafc", edgecolor="#e2e8f0")
    _style_ax(ax)

    plt.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)


def plot_centroid_heatmap(metadata: dict, output_path: Path) -> None:
    cols = metadata["feature_columns"]
    summaries = metadata["cluster_summaries"]
    matrix = np.array([[s["centroid"][c] for c in cols] for s in summaries])
    row_labels = [f"C{s['cluster_id']}: {s['label'].replace(' Profile', '')}" for s in summaries]

    fig, ax = plt.subplots(figsize=(9.2, max(3.2, 0.85 * len(summaries) + 1.4)), dpi=130)
    fig.patch.set_facecolor("white")
    im = ax.imshow(matrix, cmap="YlGnBu", aspect="auto", vmin=0, vmax=100)

    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(cols, rotation=20, ha="right", fontsize=9)
    ax.set_yticks(range(len(row_labels)))
    ax.set_yticklabels(row_labels, fontsize=9)

    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            val = matrix[i, j]
            text_color = "white" if val >= 62 else "#0f172a"
            ax.text(j, i, f"{val:.0f}", ha="center", va="center", color=text_color, fontsize=9, fontweight="bold")

    cbar = fig.colorbar(im, ax=ax, shrink=0.85)
    cbar.set_label("Centroid Score (0–100)")
    ax.set_title("K-Means Cluster Centroid Skill Profile Comparison", fontsize=11, fontweight="bold")

    plt.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)


def generate_all_charts(
    metadata: dict,
    coords_2d: np.ndarray,
    centroids_2d: np.ndarray,
    labels: np.ndarray,
    output_dir: Path,
) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    plot_elbow_silhouette(metadata["evaluation"], output_dir / "elbow_silhouette.png")
    plot_pca_clusters(coords_2d, centroids_2d, labels, metadata, output_dir / "pca_clusters.png")
    plot_centroid_heatmap(metadata, output_dir / "centroid_heatmap.png")
    return {
        "elbow_silhouette": "images/charts/elbow_silhouette.png",
        "pca_clusters": "images/charts/pca_clusters.png",
        "centroid_heatmap": "images/charts/centroid_heatmap.png",
    }
