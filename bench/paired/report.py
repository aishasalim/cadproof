"""Rebuild the published scorecard offline and require a complete paired sample."""

import json
from collections import Counter
from pathlib import Path
from statistics import median

from score import score, verify
from tasks import TASKS

HERE = Path(__file__).resolve().parent
LOCAL = "mlx:mlx-community/Qwen2.5-0.5B-Instruct-4bit"


def report():
    verify()
    lines = [
        "# Recorded results",
        "",
        "Times are median seconds per model call. Tokens and reported USD are totals per row. Scoring and Cadproof execution are excluded.",
        "",
        "| Experiment | Model | Mode | Passed | Invalid output format | Seconds | Output tokens | USD |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for filename, label in [
        ("runs", "10 per call"),
        ("single", "Single"),
        ("example", "Single with example"),
    ]:
        calls = [
            json.loads(line)
            for line in (HERE / f"{filename}.jsonl").read_text().splitlines()
        ]
        main = filename == "runs"
        aliases = ["haiku", "sonnet", "opus", LOCAL] if main else [LOCAL]
        if any(
            r["alias"] not in aliases
            or len(r["ids"]) != (10 if main else 1)
            or r.get("example", False) != (filename == "example")
            for r in calls
        ):
            raise ValueError(filename)
        rows = score(calls)
        for alias in aliases:
            for mode in ("direct", "cadproof"):

                def select(data, alias=alias, mode=mode):
                    return [
                        r for r in data if r["alias"] == alias and r["mode"] == mode
                    ]

                group = select(calls)
                results = select(rows)
                if {(r["trial"], r["task"]) for r in results} != {
                    (n, t) for n in range(2 if main else 1) for t in TASKS
                }:
                    raise ValueError("incomplete run")
                counts = Counter(r["outcome"] for r in results)
                model = ", ".join(sorted({r["model"] for r in group}))
                sec = median(r["seconds"] for r in group)
                tokens = sum(r["output_tokens"] for r in group)
                cost = (
                    "—"
                    if alias == LOCAL
                    else f"{sum(r['reported_usd'] for r in group):.4f}"
                )
                lines.append(
                    f"| {label} | {model} | {mode} | {counts['pass']}/{len(results)} | {counts['invalid batch']} | {sec:.2f} | {tokens} | {cost} |"
                )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (HERE / "RESULTS.md").write_text(report())
