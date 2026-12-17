# Translation Loop Evaluation Report

## 1. Setup
We evaluated a blind `EN -> FR -> HE -> EN` back-translation pipeline in the **Technology Management** domain using Antigravity CLI (`agy`) and Gemini only:
- **Agents & Models:** Three isolated translators (`translator-fr`, `translator-he`, `translator-en` on `gemini-4-hydrogen-medium`) and an independent QA judge ([versions/judge.md](versions/judge.md) on `gemini-4-hydrogen-high`). Each call ran in a fresh `agy --new-project` session inside a temporary workspace.
- **Test Texts:** Four 71–78 word texts — [t1.txt](texts/t1.txt) (academic abstract), [t2.txt](texts/t2.txt) (news item), [t3.txt](texts/t3.txt) (idiom-rich informal), and [t4.txt](texts/t4.txt) (factual: names, numbers, date, negations).
- **Noise & Seed:** Five pre-translation conditions (`none 0%`, `char 20%`, `char 40%`, `word 20%`, `word 40%`) applied before `translator-fr` only with `seed=42` (`noise.py`).

## 2. Results
- **Version A ([results/A.csv](results/A.csv), [runs/log-A.jsonl](runs/log-A.jsonl)):** Across 20 loops, mean `cosine_sim` dropped mildly under character noise (`0.9405` at 0% → `0.9315` at 20% → `0.8978` at 40%) and sharply under word noise (`0.6285` at 20% → `0.4366` at 40%); mean `judge_score` fell from `4.50` (0%) to `3.75` (char 20%), `3.50` (char 40%), and `1.00` (word 20% & 40%). See [results/noise-A.png](results/noise-A.png).
- **Human Review ([results/human.csv](results/human.csv), [results/human-eval.json](results/human-eval.json)):** On 10 sampled pairs (`seed=1`), both `judge.meaning_preserved` and `cosine_sim >= 0.85` achieved **TP=3, TN=5, FP=2, FN=0** (`accuracy=0.80`, `precision=0.60`, `recall=1.00`, `F1=0.75`).
- **Version B & A/B Test ([results/B.csv](results/B.csv), [runs/log-B.jsonl](runs/log-B.jsonl), [results/ab.md](results/ab.md)):** Version B added a silent entity/number/date/negation checklist. Across 20 matched pairs (10,000 sign flips, `seed=0`, one-sided `alpha=0.05`), `judge_score` changed by `+0.050` (`p=0.5102`, `d=+0.098`) and `cosine_sim` by `+0.0067` (`p=0.0854`, `d=+0.322`).

## 3. Metric Limitations
- **Levenshtein similarity:** Measures surface characters only; valid paraphrases score lower than meaning-inverted sentences (`ORIG vs R1 = 0.734` vs `ORIG vs R3 = 0.759`), and mean char-noise Levenshtein slightly rebounded from `0.7899` (20%) to `0.8229` (40%).
- **Cosine similarity:** Captures topical semantics well (`0.984` vs `0.685` on `ORIG vs R1/R3`), but misses localized entity/tense errors (`t2_char_0.2` had `cosine_sim=0.983` despite *Elena Rostova* → *Elena Rosoga*).
- **LLM Judge:** Catches polarity/entity reversals when obvious, yet still produced 2 false positives on `t2_char_0.2` and `t2_char_0.4` (`score=4`, `meaning_preserved=true`) where `human_kept` flagged name/domain drift.

## 4. 10/90 Audit (Product vs. Evaluation Calls)
Counting only completed, non-overlapping CSV runs (avoiding double counting):
- **Baseline product calls (Version A translators):** `60` `agy` calls (36.6% of 164 logged calls).
- **Evaluation & ablation calls:** `104` `agy` calls (63.4%: `20` Version A judges + `80` Version B calls + `4` smoke-test calls in [smoke-A.csv](results/smoke-A.csv)), plus `41` local `judge_tools.py` runs.
- **Recorded token usage:** Version A = `382,904` in / `111,126` out (`494,030` total); Version B = `388,841` in / `122,807` out (`511,648` total); Smoke A = `19,821` in / `4,212` out (`24,033` total); **Grand total = `791,566` input + `238,145` output = `1,029,711` tokens**. Per-role token split (translator vs. judge within a loop), pre-checkpoint failed-run tokens, and USD cost (`cost_usd`) are `unavailable`.

## 5. Limitations
Only 4 short texts and 1 repeat per condition (`seed=42`) were tested; the 10 human labels were reviewed with AI assistance rather than independent annotators; only `Gemini 4 Hydrogen` tiers (`medium`/`high`) were available (no cross-family judge); and while each `agy` session used an isolated temp workspace (`--new-project`), global `~/.gemini/config/` discovery remains shared.

## 6. Conclusions & Next Steps
LLM translators tolerate up to 40% character noise via contextual recovery, whereas 20–40% word noise destroys meaning across all metrics. Version B's silent checklist did **not** establish a statistically significant improvement over Version A (`p = 0.5102` for `judge_score`, `p = 0.0854` for `cosine_sim`, both `> 0.05`). Next steps: expand the corpus with multi-seed repeats, use independent human annotators, and test a separate model family for judging.
