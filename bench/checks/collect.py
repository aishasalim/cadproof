"""Opt-in live Claude calls. Store answers and tool-use evidence, no transcripts."""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from cases import CLI, MODELS, digest, prompt


def run(alias, trial, enabled):
    question = prompt(trial, enabled)
    cmd = [
        "claude",
        "-p",
        question,
        "--model",
        alias,
        "--tools",
        "",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--verbose",
        "--output-format",
        "stream-json",
    ]
    tool = "mcp__cadproof__cadproof_check"
    if enabled:
        cmd += [
            "--mcp-config",
            json.dumps(
                {"mcpServers": {"cadproof": {"command": str(CLI), "args": ["mcp"]}}}
            ),
            "--allowedTools",
            tool,
        ]
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        lines = subprocess.check_output(
            cmd, cwd=tmp, timeout=300, text=True
        ).splitlines()
    events = list(map(json.loads, lines))
    last = events[-1]
    if last["type"] != "result" or last.get("is_error"):
        raise ValueError("incomplete session")
    calls = {}
    for ev in events:
        if ev["type"] not in ("assistant", "user"):
            continue
        for block in ev["message"]["content"]:
            if not isinstance(block, dict):
                continue
            if block["type"] == "tool_use":
                if block["name"] != tool:
                    raise ValueError("unexpected tool")
                calls[block["id"]] = {
                    "project": block["input"].get("project_toml"),
                    "ok": False,
                }
            elif block["type"] == "tool_result" and block["tool_use_id"] in calls:
                calls[block["tool_use_id"]]["ok"] = not block.get("is_error", False)
    return {
        "alias": alias,
        "model": list(last["modelUsage"]),
        "enabled": enabled,
        "trial": trial,
        "prompt_hash": digest(question),
        "calls": list(calls.values()),
        "reply": last["result"],
        "output_tokens": last["usage"]["output_tokens"],
        "seconds": round(time.monotonic() - start, 2),
    }


if __name__ == "__main__":
    out = Path(sys.argv[1])
    done = (
        {
            (r["alias"], r["trial"], r["enabled"])
            for r in map(json.loads, out.read_text().splitlines())
        }
        if out.exists()
        else set()
    )
    for t in range(2):
        for j, m in enumerate(MODELS):
            for enabled in [True, False][:: 1 if (j + t) % 2 == 0 else -1]:
                if (m, t, enabled) in done:
                    continue
                r = run(m, t, enabled)
                print(m, t, enabled, len(r["calls"]), r["seconds"], flush=True)
                with out.open("a") as f:
                    print(json.dumps(r), file=f)
