# Stage 11: A/B Statistical Comparison

- **Matched pairs:** 20 unique `(text, noise, level)` pairs
- **Null hypothesis (H0):** Version B is not better than Version A (`mean(B - A) <= 0`)
- **Test:** One-sided paired sign-flip permutation test (10,000 flips, `seed=0`, `alpha=0.05`)

| Metric | Mean A | Mean B | Mean Diff (B - A) | Effect Size (d) | p-value | Significant (p <= 0.05) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `judge_score` | 2.750000 | 2.800000 | +0.050000 | +0.0980 | 0.5102 | No |
| `cosine_sim` | 0.766974 | 0.773700 | +0.006726 | +0.3218 | 0.0854 | No |

## Conclusions
- **`judge_score`:** Improvement was not statistically established (`p = 0.5102 > 0.05`); fail to reject H0.
- **`cosine_sim`:** Improvement was not statistically established (`p = 0.0854 > 0.05`); fail to reject H0.
