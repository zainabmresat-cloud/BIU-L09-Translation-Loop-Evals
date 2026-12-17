"""Helper functions for running isolated Antigravity CLI translation loops."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any

TRANSLATOR_MODEL = "gemini-4-hydrogen-medium"
JUDGE_MODEL = "gemini-4-hydrogen-high"
RATE_LIMIT_MARKERS = ("429", "rate limit", "resource exhausted", "too many requests")
QUOTA_MARKERS = ("individual quota reached", "quota reached")


class QuotaReachedError(RuntimeError):
    """Raised when the Antigravity CLI reports that the individual quota is reached."""


def _extract_json_block(text: str) -> dict[str, Any]:
    """Extract the first JSON object from a response string."""
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"No JSON object found in response: {text[:200]!r}")
    return json.loads(match.group(0))


def _write_agent_md(workspace: Path, name: str, body: str, tools: list[str] | None = None) -> None:
    """Write an isolated Antigravity agent definition inside a temporary workspace."""
    agents_dir = workspace / ".agents" / "agents"
    agents_dir.mkdir(parents=True, exist_ok=True)
    tool_lines = ""
    if tools is not None:
        tool_lines = "tools:\n" + "".join(f"  - {t}\n" for t in tools)
    content = (
        f"---\nname: {name}\ndescription: Isolated {name} agent\n"
        f"model: inherit\nmainAgent: true\n{tool_lines}---\n{body.strip()}\n"
    )
    (agents_dir / f"{name}.md").write_text(content, encoding="utf-8")


def run_agy_session(
    agent_name: str,
    agent_body: str,
    model: str,
    prompt: str,
    *,
    tools: list[str] | None = None,
    extra_files: dict[str, str] | None = None,
    copy_files: list[Path] | None = None,
    mode: str | None = None,
    print_timeout: str = "120s",
    max_retries: int = 3,
) -> dict[str, Any]:
    """Run one fresh, isolated agy CLI session in a temporary workspace."""
    for attempt in range(max_retries + 1):
        with tempfile.TemporaryDirectory(prefix=f"agy_{agent_name}_") as tmp:
            ws = Path(tmp)
            _write_agent_md(ws, agent_name, agent_body, tools=tools)
            for rel_name, content in (extra_files or {}).items():
                (ws / rel_name).write_text(content, encoding="utf-8")
            for src in copy_files or []:
                shutil.copy2(src, ws / src.name)

            cmd = [
                "agy",
                "--agent", agent_name,
                "--model", model,
                "--new-project",
                "--disable-slash-commands",
                "--output-format", "json",
                "--print-timeout", print_timeout,
            ]
            if mode:
                cmd.extend(["--mode", mode])
            cmd.extend(["-p", prompt])

            proc = subprocess.run(
                cmd,
                cwd=ws,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=240,
            )
            combined = f"{proc.stdout}\n{proc.stderr}"
            if proc.returncode == 0 and proc.stdout.strip():
                data = json.loads(proc.stdout)
                if data.get("status") == "SUCCESS":
                    return data
                combined = json.dumps(data)

            if any(m in combined.lower() for m in QUOTA_MARKERS):
                raise QuotaReachedError(f"agy {agent_name} quota reached: {combined[:300]}")
            is_rate_limit = any(m in combined.lower() for m in RATE_LIMIT_MARKERS)
            if attempt < max_retries and (is_rate_limit or proc.returncode != 0):
                delay = (2 ** attempt) * 5 + random.uniform(0.5, 2.5)
                time.sleep(delay)
                continue
            raise RuntimeError(f"agy {agent_name} failed (rc={proc.returncode}): {combined[:400]}")

    raise RuntimeError(f"agy {agent_name} exhausted retries")


def sum_usage(sessions: list[dict[str, Any]]) -> tuple[int | str, int | str]:
    """Sum real input_tokens and output_tokens across sessions, or return 'unavailable'."""
    in_total = 0
    out_total = 0
    for s in sessions:
        usage = s.get("usage")
        if not isinstance(usage, dict):
            return "unavailable", "unavailable"
        in_tok = usage.get("input_tokens")
        out_tok = usage.get("output_tokens")
        if not isinstance(in_tok, int) or not isinstance(out_tok, int):
            return "unavailable", "unavailable"
        in_total += in_tok
        out_total += out_tok
    return in_total, out_total


def run_judge_tools(judge_tools_path: Path, orig_text: str, final_text: str) -> dict[str, float]:
    """Run judge_tools.py via uv in a temporary directory and return its JSON metrics."""
    with tempfile.TemporaryDirectory(prefix="jtools_") as tmp:
        ws = Path(tmp)
        orig_p = ws / "orig.txt"
        final_p = ws / "final.txt"
        orig_p.write_text(orig_text, encoding="utf-8")
        final_p.write_text(final_text, encoding="utf-8")
        proc = subprocess.run(
            ["uv", "run", str(judge_tools_path), str(orig_p), str(final_p)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"judge_tools.py failed (rc={proc.returncode}): {proc.stderr[:300]}")
        return _extract_json_block(proc.stdout)


def parse_judge_response(session_data: dict[str, Any]) -> dict[str, Any]:
    """Parse JSON evaluation from the judge CLI session response."""
    return _extract_json_block(session_data.get("response", ""))


def load_completed_loops(log_path: Path) -> dict[tuple[str, str, float], dict[str, Any]]:
    """Load valid completed loop records from JSONL, deduplicated by (text, noise, level)."""
    completed: dict[tuple[str, str, float], dict[str, Any]] = {}
    if not log_path.exists():
        return completed
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            key = (str(row["text"]), str(row["noise"]), float(row["level"]))
            completed[key] = row
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            continue
    return completed


def write_results_csv(csv_path: Path, results: dict[tuple[str, str, float], dict[str, Any]], fields: tuple[str, ...]) -> None:
    """Write deduplicated, sorted loop results to CSV."""
    rows = sorted(results.values(), key=lambda r: (r["text"], r["noise"], float(r["level"])))
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row[k] for k in fields})
