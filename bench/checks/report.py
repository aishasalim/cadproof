"""Offline replay. No model, network or agent calls."""

import argparse
import json
import math
import subprocess
import tempfile
import tomllib
from pathlib import Path

from cases import CASES, CLI, FIELDS, HERE, MODELS, digest, project, prompt
from patterns import evaluate


def verify_engine():
    with tempfile.TemporaryDirectory() as tmp:
        spec = Path(tmp) / "checks.toml"
        spec.write_text(project(0))
        r = subprocess.run(
            [CLI, "check", spec], capture_output=True, check=False, timeout=30
        )
        if r.returncode != 1:
            raise AssertionError(r)
        checks = json.loads(r.stdout)["checks"]
        if len(checks) != len(CASES) or {c["name"] for c in checks} != set(CASES):
            raise AssertionError("missing cases")
        for c in checks:
            kind, _, gold = CASES[c["name"]]
            if c["pass"] != gold[0] or not all(
                math.isclose(c["values"][k], v, rel_tol=1e-10)
                for k, v in zip(FIELDS[kind], gold[1:])
            ):
                raise AssertionError(c)


def parse(text):
    text = text.strip()
    if text.startswith(("```json\n", "```\n")) and text.endswith("```"):
        text = text.split("\n", 1)[1][:-3]
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else {}
    except ValueError:
        return {}


def grade(v, gold):
    if not isinstance(v, list) or not v:
        return (False,) * 4
    decision = v[0] is gold[0]

    def close(tol):
        return len(v) >= len(gold) and all(
            type(a) in (int, float) and math.isclose(a, b, rel_tol=tol)
            for a, b in zip(v[1:], gold[1:])
        )

    return (
        decision,
        decision and close(0.001),
        decision and close(0.00001),
        decision and close(0.001) and len(v) == len(gold),
    )


def read(path):
    data = {}
    for r in map(json.loads, path.read_text().splitlines()):
        m, t, on = r["alias"], r["trial"], r["enabled"]
        key = (m, t, on)
        if key in data or digest(prompt(t, on)) != r["prompt_hash"]:
            raise ValueError(key)
        if on:
            if not any(
                c["ok"] and tomllib.loads(c["project"]) == tomllib.loads(project(t))
                for c in r["calls"]
            ):
                raise ValueError(("no matching MCP result", key))
        elif r["calls"]:
            raise ValueError("unexpected tool")
        obj = parse(r["reply"])
        data[key] = (r, {k: grade(obj.get(k), v[2]) for k, v in CASES.items()})
    if set(data) != {
        (m, t, on) for m in MODELS for t in (0, 1) for on in (False, True)
    }:
        raise ValueError("incomplete run")
    return data


def report(path):
    verify_engine()
    data = read(path)
    lines = [
        "# Claude with and without Cadproof",
        "",
        "Each cell shows **without tools → with Cadproof MCP**. A correct answer needs the right verdict and all requested numbers within 0.1% of the reference. Each of the 12 cases ran twice per model and condition.",
        "",
        "| Model | Fits /6 | Beams /6 | Bearings /6 | Thermal /6 | Total /24 |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    def pair(m, keys, index=1):
        return " → ".join(
            str(sum(data[m, t, on][1][k][index] for t in (0, 1) for k in keys))
            for on in (False, True)
        )

    for m in MODELS:
        cells = [
            pair(m, [k for k in CASES if CASES[k][0] == family]) for family in FIELDS
        ]
        lines.append("| " + " | ".join([m.title(), *cells, pair(m, CASES)]) + " |")
    lines += [
        "",
        "## Decisions, precision and usage",
        "",
        "Each row covers two 12-case sessions. Seconds include Claude CLI startup and any tool calls. Strict format also requires exactly the requested array length.",
        "",
        "| Model | Mode | Verdict /24 | Verdict + 0.1% | Verdict + 0.001% | Strict format + 0.1% | Output tokens | Seconds |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for m in MODELS:
        for on in (False, True):
            group = [data[m, t, on] for t in (0, 1)]
            counts = [
                str(sum(v[i] for _, scores in group for v in scores.values()))
                for i in range(4)
            ]
            lines.append(
                "| "
                + " | ".join(
                    [
                        m.title(),
                        "MCP" if on else "Direct",
                        *counts,
                        f"{sum(r['output_tokens'] for r, _ in group):,}",
                        f"{sum(r['seconds'] for r, _ in group):.2f}",
                    ]
                )
                + " |"
            )
    lines += [
        "",
        "## Individual tasks",
        "",
        "Scores out of two. Target arrays start with the required verdict. See [case inputs and units](cases.py).",
        "",
        "| Case | Target | Haiku | Sonnet | Opus |",
        "|---|---|---:|---:|---:|",
    ]
    for k, (family, _, gold) in CASES.items():
        target = ", ".join(
            ["pass" if gold[0] else "fail", *[f"{n:.7g}" for n in gold[1:]]]
        )
        lines.append(
            "| "
            + " | ".join([f"{k} {family}", target, *[pair(m, [k]) for m in MODELS]])
            + " |"
        )
    lines += [
        "",
        "## STEP defect detection",
        "",
        "One exported plate per row. Both checks use the same STEP file. The last column adds a 0.1 mm radial limit at each of four specified centers.",
        "",
        "| Plate | Expected | Size and count | With XY positions |",
        "|---|---|---|---|",
    ]
    for name, *states in evaluate():
        lines.append(
            "| " + " | ".join([name, *["Pass" if b else "Fail" for b in states]]) + " |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("log", nargs="?", type=Path, default=HERE / "runs.jsonl")
    print(report(parser.parse_args().log))
