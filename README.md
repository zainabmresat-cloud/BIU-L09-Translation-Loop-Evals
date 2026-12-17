# L09-Evals: Blind Translation Loop Evaluation

An empirical evaluation harness for a blind multi-hop back-translation pipeline (`English -> French -> Hebrew -> English`) in the **Technology Management** domain, built on **Antigravity CLI (`agy`)** and **Gemini** models.

For the full one-page evaluation report, see **[evals.md](evals.md)**.

## Project Structure

```text
.agents/agents/       # Antigravity CLI agent definitions (translator-fr/he/en, judge)
texts/                # 4 source English texts (t1.txt - t4.txt)
versions/             # Prompt instructions for Version A, Version B, and judge.md
runs/                 # Full intermediate JSONL logs (log-A.jsonl, log-B.jsonl, smoke-log-A.jsonl, t1-loop.md)
results/              # CSV metrics (A.csv, B.csv, smoke-A.csv), human.csv, human-eval.json, ab.md, noise-A.png
noise.py              # Reproducible character and word noise injector (stdlib only)
judge_tools.py        # Levenshtein & multilingual MiniLM cosine similarity CLI (PEP 723)
run_loop.py           # Parallel, checkpointed, quota-safe experiment runner
loop_helpers.py       # Isolated temp-workspace agy session & CSV/JSONL helpers
plot.py               # Generates results/noise-A.png from results/A.csv
ab_test.py            # Paired sign-flip permutation test comparing Version A vs B
evals.md              # Final Stage 12 evaluation report
```

## Installation & Execution

Requires Python 3.10+, [`uv`](https://docs.astral.sh/uv/), and the Antigravity CLI (`agy`). Dependencies for `judge_tools.py` (`sentence-transformers==3.4.1`, `scikit-learn==1.6.1`, `rapidfuzz`) and `plot.py` (`matplotlib`) are declared inline via PEP 723.

```powershell
# Verify registered Antigravity agents
agy agents

# Noise demo
uv run noise.py texts/t4.txt --type char --level 0.2 --seed 42

# Similarity metrics CLI
uv run judge_tools.py FILE_A FILE_B

# Run experiments (supports --smoke-test and --resume)
uv run run_loop.py --version A --workers 2 --resume
uv run run_loop.py --version B --workers 2 --resume

# Generate noise plot and run A/B permutation test
uv run plot.py
uv run ab_test.py
```

## Antigravity CLI & Gemini Models

- **Translators (`translator-fr`, `translator-he`, `translator-en`):** `gemini-4-hydrogen-medium`
- **QA Judge (`judge`):** `gemini-4-hydrogen-high`
- Each call runs in a fresh `agy --new-project --disable-slash-commands --output-format json` session inside an isolated temporary directory so translators never see the original text, prior stages, or workspace files.

## Results Summary

- **Version A ([results/A.csv](results/A.csv)):** 20 loops (80 `agy` calls; `382,904` input + `111,126` output tokens). Mean `judge_score` = `2.75`, mean `cosine_sim` = `0.766974`.
- **Version B ([results/B.csv](results/B.csv)):** 20 loops (80 `agy` calls; `388,841` input + `122,807` output tokens). Mean `judge_score` = `2.80`, mean `cosine_sim` = `0.773700`.
- **Human Review ([results/human.csv](results/human.csv), [results/human-eval.json](results/human-eval.json)):** On 10 sampled pairs (`seed=1`, AI-assisted review), both `judge.meaning_preserved` and `cosine_sim >= 0.85` scored `TP=3, TN=5, FP=2, FN=0` (`accuracy=0.80`, `F1=0.75`).

### Noise Degradation (Version A)

![Version A Noise Degradation](results/noise-A.png)

## Statistical Conclusions ([results/ab.md](results/ab.md))

Paired one-sided sign-flip permutation test across all 20 matched `(text, noise, level)` pairs (`10,000` flips, `seed=0`, `alpha=0.05`):
- **`judge_score`:** Mean diff = `+0.050000`, effect size = `+0.0980`, **`p = 0.5102`** (`> 0.05`)
- **`cosine_sim`:** Mean diff = `+0.006726`, effect size = `+0.3218`, **`p = 0.0854`** (`> 0.05`)

Improvement in Version B over Version A was **not statistically established**.

## Limitations

- Small corpus (4 texts, 1 repeat per condition with `seed=42`).
- The 10 human labels were reviewed with AI assistance rather than independent annotators.
- Only `Gemini 4 Hydrogen` tiers (`medium`/`high`) were available on the account (no cross-family judge).
- `agy --output-format json` does not report USD cost (`cost_usd` recorded as `unavailable`), and global `~/.gemini/config/` discovery remains shared across CLI sessions.
