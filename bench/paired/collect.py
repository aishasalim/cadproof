"""Opt-in model calls, no execution of replies."""

import argparse
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

from tasks import batches, question_for


def submit(name, question, local):
    if name.startswith("mlx:"):
        from mlx_lm import generate, load

        if name not in local:
            local[name] = load(name[4:])
        m, tok = local[name]
        text = tok.apply_chat_template(
            [{"role": "user", "content": question}],
            tokenize=False,
            add_generation_prompt=True,
        )
        reply = generate(m, tok, prompt=text, max_tokens=1024, verbose=False)
        return {
            "model": name[4:],
            "reply": reply,
            "output_tokens": len(tok.encode(reply)),
        }
    if name not in ("haiku", "sonnet", "opus"):
        raise ValueError("unknown model")
    with tempfile.TemporaryDirectory() as tmp:
        raw = subprocess.check_output(
            [
                "claude",
                "-p",
                question,
                "--model",
                name,
                "--tools",
                "",
                "--strict-mcp-config",
                "--no-session-persistence",
                "--output-format",
                "json",
            ],
            cwd=tmp,
            timeout=180,
            text=True,
        )
    data = json.loads(raw)
    if data.get("is_error"):
        raise RuntimeError(data["result"])
    return {
        "model": ",".join(data["modelUsage"]),
        "reply": data["result"],
        "output_tokens": data["usage"]["output_tokens"],
        "reported_usd": data.get("total_cost_usd"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument(
        "--single",
        action="store_true",
        help="One call per case instead of one per 10 cases",
    )
    ap.add_argument("--example", action="store_true")
    args = ap.parse_args()
    done = set()
    if args.out.exists():
        for line in args.out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["alias"], r["trial"], r["prompt_hash"]))
    local = {}
    with args.out.open("a") as file:
        for trial in range(args.repeats):
            groups = (
                ([i] for batch in batches(trial) for i in batch)
                if args.single
                else batches(trial)
            )
            for ids in groups:
                for name in args.models:
                    for mode in (
                        ["direct", "cadproof"]
                        if trial % 2 == 0
                        else ["cadproof", "direct"]
                    ):
                        question = question_for(ids, mode, args.example)
                        digest = hashlib.sha256(question.encode()).hexdigest()
                        if (name, trial, digest) in done:
                            continue
                        start = time.monotonic()
                        res = submit(name, question, local)
                        res.update(
                            alias=name,
                            example=args.example,
                            trial=trial,
                            ids=ids,
                            mode=mode,
                            prompt_hash=digest,
                            seconds=round(time.monotonic() - start, 3),
                        )
                        print(json.dumps(res), file=file, flush=True)
                        print(name, trial, ids[0], mode, res["seconds"], flush=True)


if __name__ == "__main__":
    main()
