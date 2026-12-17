# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "matplotlib",
# ]
# ///
"""Plot Version A translation degradation across character and word noise levels."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt


def aggregate_means(csv_path: Path) -> dict[tuple[str, float], dict[str, float]]:
    """Compute mean cosine_sim, levenshtein_sim, and judge_score/5 per (noise, level)."""
    buckets: dict[tuple[str, float], list[dict[str, float]]] = {}
    with csv_path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["noise"], float(row["level"]))
            buckets.setdefault(key, []).append({
                "cosine_sim": float(row["cosine_sim"]),
                "levenshtein_sim": float(row["levenshtein_sim"]),
                "judge_norm": float(row["judge_score"]) / 5.0,
            })

    return {
        key: {
            metric: mean(item[metric] for item in items)
            for metric in ("cosine_sim", "levenshtein_sim", "judge_norm")
        }
        for key, items in buckets.items()
    }


def make_plot(means: dict[tuple[str, float], dict[str, float]], out_path: Path) -> None:
    """Render two-panel noise degradation chart and save to out_path."""
    levels = [0.0, 0.2, 0.4]
    x_labels = ["0%", "20%", "40%"]
    series_spec = (
        ("cosine_sim", "cosine_sim", "o"),
        ("levenshtein_sim", "levenshtein_sim", "s"),
        ("judge_norm", "judge_score / 5", "^"),
    )

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True)
    for ax, noise_type, title in zip(
        axes,
        ("char", "word"),
        ("Character Noise", "Word Noise"),
    ):
        for key_name, label, marker in series_spec:
            ys = [
                means[("none", 0.0) if lvl == 0.0 else (noise_type, lvl)][key_name]
                for lvl in levels
            ]
            ax.plot(x_labels, ys, marker=marker, linewidth=2, label=label)
        ax.set_title(title)
        ax.set_xlabel("Noise Level")
        ax.set_ylim(0, 1.05)
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.legend(loc="lower left")

    axes[0].set_ylabel("Mean Score (0 to 1)")
    fig.suptitle("Version A: Translation Quality vs. Input Noise (Mean Across t1-t4)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main() -> None:
    """CLI entry point for generating noise degradation plots."""
    parser = argparse.ArgumentParser(description="Plot translation evaluation results.")
    parser.add_argument("--input", type=Path, default=Path("results/A.csv"))
    parser.add_argument("--output", type=Path, default=Path("results/noise-A.png"))
    args = parser.parse_args()

    means = aggregate_means(args.input)
    make_plot(means, args.output)
    for (noise, lvl), vals in sorted(means.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        print(
            f"{noise:5s} {int(lvl * 100):2d}% | "
            f"cosine_sim={vals['cosine_sim']:.4f} | "
            f"levenshtein_sim={vals['levenshtein_sim']:.4f} | "
            f"judge_score/5={vals['judge_norm']:.4f}"
        )
    print(f"Saved plot: {args.output}")


if __name__ == "__main__":
    main()
