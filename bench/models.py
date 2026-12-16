"""Opt-in, single-prompt geometry benchmark. Run with Python 3.11+ and a release build."""

import argparse
import json
import math
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "target/release/cadproof"
PROMPT = """Return only a JSON array of four objects in order. Each is a Cadproof four-hole plate in mm. Include only numeric width, height, thickness, string screw (such as M3), and pitch [horizontal,vertical] giving the center-to-center spacings. The pattern is centered.
1. 90 by 60 by 3 with M3 holes inset 5 from each edge.
2. 120 wide, 45 tall, 4 thick. M5 centers 8 from the left and right edges, 6 from top and bottom.
3. A 2 mm plate with M4 clearance holes centered at (+/-31.5, +/-19) relative to plate center. Leave 9 mm from every hole center to each adjacent edge.
4. 10 cm square, 0.3 cm thick, M6 holes on an 8 by 7 cm rectangle."""
EXPECTED = [
    (90, 60, 3, "M3", 80, 50, 3.4),
    (120, 45, 4, "M5", 104, 33, 5.5),
    (81, 56, 2, "M4", 63, 38, 4.5),
    (100, 100, 3, "M6", 80, 70, 6.6),
]


def query(model):
    if model.startswith("mlx:"):
        from mlx_lm import generate, load

        name = model[4:]
        m, tok = load(name)
        prompt = tok.apply_chat_template(
            [{"role": "user", "content": PROMPT}],
            tokenize=False,
            add_generation_prompt=True,
        )
        reply = generate(m, tok, prompt=prompt, max_tokens=512, verbose=False)
        return reply, {"model": name, "output_tokens": len(tok.encode(reply))}
    if model not in ("haiku", "sonnet", "opus"):
        raise ValueError("use haiku, sonnet, opus or mlx:MODEL")
    with tempfile.TemporaryDirectory() as tmp:
        raw = subprocess.check_output(
            [
                "claude",
                "-p",
                PROMPT,
                "--model",
                model,
                "--tools",
                "",
                "--strict-mcp-config",
                "--no-session-persistence",
                "--output-format",
                "json",
            ],
            cwd=tmp,
            timeout=150,
            text=True,
        )
    data = json.loads(raw)
    if data.get("is_error"):
        raise RuntimeError(data["result"])
    return data["result"], {
        "model": list(data["modelUsage"]),
        "output_tokens": data["usage"]["output_tokens"],
        "reported_usd": data.get("total_cost_usd"),
    }


def evaluate(reply):
    # Never interpret model output as code, commands, file paths or tool names.
    try:
        specs = json.loads(
            reply.strip()
            .removeprefix("```json")
            .removeprefix("```")
            .removesuffix("```")
        )
    except ValueError:
        return [False] * len(EXPECTED)
    if not isinstance(specs, list) or len(specs) != len(EXPECTED):
        return [False] * len(EXPECTED)
    scores = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, (spec, expected) in enumerate(zip(specs, EXPECTED)):
            try:
                w, h, t, screw, x, y, d = expected
                assert set(spec) == {"width", "height", "thickness", "screw", "pitch"}
                assert [
                    spec[k] for k in ("width", "height", "thickness", "screw", "pitch")
                ] == [w, h, t, screw, [x, y]]
                folder = Path(tmp)
                source = folder / "input.toml"
                file = folder / f"{i}.step"
                source.write_text(
                    "\n".join(f"{k}={json.dumps(v)}" for k, v in spec.items())
                )
                result = json.loads(
                    subprocess.check_output([CLI, "plate", source, file])
                )
                holes = json.loads(subprocess.check_output([CLI, "inspect", file]))
                assert result["verdict"] == "pass" and len(holes) == 4
                assert {(a["origin_mm"][0], a["origin_mm"][1]) for a in holes} == {
                    (u * x / 2, v * y / 2) for u in [-1, 1] for v in [-1, 1]
                }
                assert all(
                    a["kind"] == "hole" and math.isclose(a["diameter_mm"], d)
                    for a in holes
                )
                scores.append(True)
            except (
                ValueError,
                TypeError,
                AssertionError,
                KeyError,
                subprocess.CalledProcessError,
            ):
                scores.append(False)
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+")
    args = parser.parse_args()
    if not CLI.is_file():
        parser.error("cargo build --release --locked first")
    if not __debug__:
        parser.error("run without Python optimization")
    for name in args.models:
        start = time.monotonic()
        try:
            reply, info = query(name)
            elapsed = time.monotonic() - start
            scores = evaluate(reply)
            print(
                json.dumps(
                    dict(
                        **info,
                        alias=name,
                        seconds=round(elapsed, 2),
                        passed=sum(scores),
                        scores=scores,
                        reply=reply,
                    )
                ),
                flush=True,
            )
        except Exception as exc:
            print(json.dumps({"alias": name, "error": str(exc)}), flush=True)
