"""Stage 8 translation loop runner using isolated Antigravity CLI sessions."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys
import time
from typing import Any

from loop_helpers import (
    JUDGE_MODEL,
    QuotaReachedError,
    TRANSLATOR_MODEL,
    load_completed_loops,
    parse_judge_response,
    run_agy_session,
    run_judge_tools,
    sum_usage,
    write_results_csv,
)
from noise import char_noise, word_noise

CONDITIONS = (("none", 0.0), ("char", 0.2), ("char", 0.4), ("word", 0.2), ("word", 0.4))
CSV_FIELDS = (
    "text", "noise", "level", "cosine_sim", "levenshtein_sim", "judge_score",
    "meaning_preserved", "input_tokens", "output_tokens", "cost_usd", "seconds",
)
SEED = 42


def apply_noise(text: str, noise_type: str, level: float) -> str:
    """Apply configured noise before the first translator only."""
    if noise_type == "char":
        return char_noise(text, level, SEED)
    if noise_type == "word":
        return word_noise(text, level, SEED)
    return text


def run_single_loop(
    text_path: Path,
    noise_type: str,
    level: float,
    instructions: dict[str, str],
    judge_tools_path: Path,
) -> dict[str, Any]:
    """Run one complete blind EN->FR->HE->EN loop plus independent judge evaluation."""
    t0 = time.monotonic()
    original = text_path.read_text(encoding="utf-8")
    noisy_input = apply_noise(original, noise_type, level)

    s_fr = run_agy_session("translator-fr", instructions["fr"], TRANSLATOR_MODEL, noisy_input)
    french = s_fr["response"].strip()

    s_he = run_agy_session("translator-he", instructions["he"], TRANSLATOR_MODEL, french)
    hebrew = s_he["response"].strip()

    s_en = run_agy_session("translator-en", instructions["en"], TRANSLATOR_MODEL, hebrew)
    final_en = s_en["response"].strip()

    metrics = run_judge_tools(judge_tools_path, original, final_en)
    s_judge = run_agy_session(
        "judge", instructions["judge"], JUDGE_MODEL,
        "Read orig.txt, final.txt, and metrics.json (precomputed uv run judge_tools.py output), then reply ONLY with the required JSON.",
        tools=["read_file"],
        extra_files={"orig.txt": original, "final.txt": final_en, "metrics.json": json.dumps(metrics)},
        print_timeout="120s",
    )
    judge_json = parse_judge_response(s_judge)
    in_tok, out_tok = sum_usage([s_fr, s_he, s_en, s_judge])
    elapsed = round(time.monotonic() - t0, 2)

    return {
        "text": text_path.stem, "noise": noise_type, "level": level, "seed": SEED,
        "original": original, "noisy_input": noisy_input, "french": french,
        "hebrew": hebrew, "final_english": final_en, "judge": judge_json,
        "cosine_sim": judge_json.get("cosine_sim", "unavailable"),
        "levenshtein_sim": judge_json.get("levenshtein_sim", "unavailable"),
        "judge_score": judge_json.get("score", "unavailable"),
        "meaning_preserved": judge_json.get("meaning_preserved", "unavailable"),
        "input_tokens": in_tok, "output_tokens": out_tok,
        "cost_usd": "unavailable", "seconds": elapsed,
    }


def main() -> None:
    """CLI entry point for running the translation evaluation loops."""
    parser = argparse.ArgumentParser(description="Run blind translation evaluation loops.")
    parser.add_argument("--version", choices=("A", "B"), required=True, help="Prompt version")
    parser.add_argument("--workers", type=int, default=4, help="Parallel worker count")
    parser.add_argument("--smoke-test", action="store_true", help="Run only t1 with none 0 into smoke outputs")
    parser.add_argument("--resume", action="store_true", help="Resume from existing JSONL log, skipping completed conditions")
    args = parser.parse_args()

    ver_dir = Path("versions") / args.version
    instructions = {
        "fr": (ver_dir / "translator-fr.md").read_text(encoding="utf-8"),
        "he": (ver_dir / "translator-he.md").read_text(encoding="utf-8"),
        "en": (ver_dir / "translator-en.md").read_text(encoding="utf-8"),
        "judge": Path("versions/judge.md").read_text(encoding="utf-8"),
    }
    judge_tools_path = Path("judge_tools.py").resolve()
    texts = [Path("texts/t1.txt")] if args.smoke_test else sorted(Path("texts").glob("t*.txt"))
    conditions = [("none", 0.0)] if args.smoke_test else CONDITIONS

    prefix = f"smoke-{args.version}" if args.smoke_test else args.version
    log_path = Path("runs") / (f"smoke-log-{args.version}.jsonl" if args.smoke_test else f"log-{args.version}.jsonl")
    csv_path = Path("results") / f"{prefix}.csv"

    results = load_completed_loops(log_path) if args.resume else {}
    log_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in results.values()), encoding="utf-8")
    if args.resume:
        write_results_csv(csv_path, results, CSV_FIELDS)

    all_tasks = [(t, n, lvl) for t in texts for (n, lvl) in conditions]
    pending = [(t, n, lvl) for (t, n, lvl) in all_tasks if (t.stem, n, float(lvl)) not in results]
    print(f"Total: {len(all_tasks)} | Resumed: {len(results)} | Pending: {len(pending)}")

    pool = ThreadPoolExecutor(max_workers=max(1, args.workers))
    futs = {pool.submit(run_single_loop, t, n, lvl, instructions, judge_tools_path): (t, n, lvl) for t, n, lvl in pending}
    try:
        for fut in as_completed(futs):
            row = fut.result()
            key = (row["text"], row["noise"], float(row["level"]))
            if key not in results:
                results[key] = row
                with log_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    f.flush()
                write_results_csv(csv_path, results, CSV_FIELDS)
    except QuotaReachedError as exc:
        pool.shutdown(wait=False, cancel_futures=True)
        print(f"Stopped safely on quota limit ({len(results)}/{len(all_tasks)} saved). Re-run with --resume. Error: {exc}")
        sys.exit(1)
    pool.shutdown(wait=True)

    write_results_csv(csv_path, results, CSV_FIELDS)
    print(f"Completed {len(results)}/{len(all_tasks)} loop(s). Log: {log_path} | CSV: {csv_path}")


if __name__ == "__main__":
    main()
