"""Paired permutation test comparing Version A and Version B results."""

from __future__ import annotations

import csv
from pathlib import Path
import random
from statistics import mean, stdev

N_PERMS = 10_000
SEED = 0
ALPHA = 0.05


def load_paired_results(
    path_a: Path, path_b: Path
) -> list[tuple[tuple[str, str, float], dict[str, str], dict[str, str]]]:
    """Load and pair results/A.csv and results/B.csv by (text, noise, level)."""
    with path_a.open(encoding="utf-8") as fa:
        map_a = {
            (r["text"], r["noise"], float(r["level"])): r
            for r in csv.DictReader(fa)
        }
    with path_b.open(encoding="utf-8") as fb:
        map_b = {
            (r["text"], r["noise"], float(r["level"])): r
            for r in csv.DictReader(fb)
        }
    if len(map_a) != 20 or len(map_b) != 20 or set(map_a) != set(map_b):
        raise ValueError(
            f"Expected 20 matched pairs; got A={len(map_a)}, B={len(map_b)}, "
            f"diff={set(map_a) ^ set(map_b)}"
        )
    return [(k, map_a[k], map_b[k]) for k in sorted(map_a)]


def paired_permutation_test(
    vals_a: list[float], vals_b: list[float], n_perms: int = N_PERMS, seed: int = SEED
) -> dict[str, float]:
    """Run one-sided paired sign-flip permutation test (H1: B > A)."""
    diffs = [b - a for a, b in zip(vals_a, vals_b)]
    obs_diff = mean(diffs)
    sd_diff = stdev(diffs)
    effect_size = obs_diff / sd_diff if sd_diff > 0 else 0.0

    rng = random.Random(seed)
    ge_count = 0
    for _ in range(n_perms):
        perm_mean = sum(d if rng.random() < 0.5 else -d for d in diffs) / len(diffs)
        if perm_mean >= obs_diff:
            ge_count += 1

    return {
        "mean_a": mean(vals_a),
        "mean_b": mean(vals_b),
        "mean_diff": obs_diff,
        "sd_diff": sd_diff,
        "effect_size": effect_size,
        "p_value": ge_count / n_perms,
    }


def main() -> None:
    """Run paired permutation tests on judge_score and cosine_sim and save results/ab.md."""
    pairs = load_paired_results(Path("results/A.csv"), Path("results/B.csv"))
    metrics = {}
    for col in ("judge_score", "cosine_sim"):
        vals_a = [float(ra[col]) for _, ra, _ in pairs]
        vals_b = [float(rb[col]) for _, _, rb in pairs]
        metrics[col] = paired_permutation_test(vals_a, vals_b)

    lines = [
        "# Stage 11: A/B Statistical Comparison",
        "",
        f"- **Matched pairs:** {len(pairs)} unique `(text, noise, level)` pairs",
        "- **Null hypothesis (H0):** Version B is not better than Version A (`mean(B - A) <= 0`)",
        f"- **Test:** One-sided paired sign-flip permutation test ({N_PERMS:,} flips, `seed={SEED}`, `alpha={ALPHA}`)",
        "",
        "| Metric | Mean A | Mean B | Mean Diff (B - A) | Effect Size (d) | p-value | Significant (p <= 0.05) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for col, res in metrics.items():
        sig = "Yes" if res["p_value"] <= ALPHA else "No"
        lines.append(
            f"| `{col}` | {res['mean_a']:.6f} | {res['mean_b']:.6f} | "
            f"{res['mean_diff']:+.6f} | {res['effect_size']:+.4f} | "
            f"{res['p_value']:.4f} | {sig} |"
        )

    lines.extend(["", "## Conclusions"])
    for col, res in metrics.items():
        if res["p_value"] <= ALPHA:
            lines.append(
                f"- **`{col}`:** Statistically significant improvement (`p = {res['p_value']:.4f} <= {ALPHA}`); reject H0."
            )
        else:
            lines.append(
                f"- **`{col}`:** Improvement was not statistically established (`p = {res['p_value']:.4f} > {ALPHA}`); fail to reject H0."
            )

    report = "\n".join(lines) + "\n"
    Path("results/ab.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
