"""Replay saved replies through bounded adapters. Never eval model output."""

import ast
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import cadquery as cq
from collect import FORMATS, prompt

HERE = Path(__file__).resolve().parent
CLI = HERE.parents[1] / "target/release/cadproof"
PLATES = [
    (90, 60, 3, 80, 50, 3.4),
    (110, 60, 4, 80, 50, 3.4),
    (101.6, 63.5, 3.175, 82.55, 50.8, 5.5),
]
SHAFTS = [
    [(12, 8), (8, 24)],
    [(10, 27), (18, 6), (10, 19), (6, 8)],
    [(19.05, 12.7), (12.7, 31.75), (9.525, 19.05)],
]
MODELS = ["haiku", "sonnet", "opus"]


def require(ok):
    if not ok:
        raise ValueError("invalid design")


@lru_cache
def reference(i):
    if i < 3:
        w, h, t, x, y, d = PLATES[i]
        s = cq.Solid.makeBox(w, h, t, (-w / 2, -h / 2, 0))
        for a in (-x / 2, x / 2):
            for b in (-y / 2, y / 2):
                s = s.cut(cq.Solid.makeCylinder(d / 2, t, (a, b, 0)))
        return s
    z = 0
    sections = []
    for d, h in SHAFTS[i - 3]:
        sections.append(cq.Solid.makeCylinder(d / 2, h, (0, 0, z)))
        z += h
    return sections[0].fuse(*sections[1:])


def numbers(args, count, low=0.01):
    require(
        isinstance(args, (list, tuple))
        and len(args) == count
        and all(type(x) in (float, int) and low <= x <= 500 for x in args)
    )
    return args


def query(text, plate, path):
    require(isinstance(text, str) and len(text) < 3000)
    node = ast.parse(text.strip(), mode="eval").body
    ops = []
    while isinstance(node, ast.Call):
        require(isinstance(node.func, ast.Attribute) and not node.keywords)
        ops.append((node.func.attr, [ast.literal_eval(a) for a in node.args]))
        node = node.func.value
    require(isinstance(node, ast.Name) and node.id == "cq")
    require(ops.pop() == ("Workplane", ["XY"]))

    def get(key):
        name, args = ops.pop()
        require(name == key)
        return args

    def top(s):
        require(get("faces") == [">Z"] and get("workplane") == [])
        return s.faces(">Z").workplane()

    s = cq.Workplane("XY")
    if plate:
        s = top(s.box(*numbers(get("box"), 3)))
        (points,) = get("pushPoints")
        require(len(points) == 4)
        s = s.pushPoints([tuple(numbers(p, 2, -500)) for p in points]).hole(
            *numbers(get("hole"), 1)
        )
    else:
        require(2 <= len(ops) <= 22)
        while ops:
            s = s.circle(*numbers(get("circle"), 1)).extrude(
                *numbers(get("extrude"), 1)
            )
            if ops:
                s = top(s)
    require(not ops)
    cq.exporters.export(s, str(path))


def proof(obj, plate, path):
    require(type(obj) == dict)
    if plate:
        keys = {"width", "height", "thickness", "screw"}
        require(set(obj) in (keys | {"inset"}, keys | {"pitch"}))
        require(obj["screw"] in ("M3", "M4", "M5", "M6"))
        numbers([obj[k] for k in ("width", "height", "thickness")], 3)
        if "pitch" in obj:
            numbers(obj["pitch"], 2)
        else:
            numbers([obj["inset"]], 1)
    else:
        require(
            set(obj) == {"kind", "steps"}
            and obj["kind"] == "shaft"
            and 1 <= len(obj["steps"]) <= 6
        )
        for pair in obj["steps"]:
            numbers(pair, 2)
    spec = path.parent / "design.toml"
    spec.write_text("\n".join(k + "=" + json.dumps(v) for k, v in obj.items()))
    cmd = ["plate", spec, path] if plate else ["design", spec, path.parent / "out"]
    run = subprocess.run(
        [CLI, *cmd],
        check=False,
        capture_output=True,
        timeout=60,
        env=dict(os.environ, CADPROOF_PYTHON=sys.executable),
    )
    if run.returncode not in (0, 3):
        raise RuntimeError(run.stderr.decode()[:300])
    if not plate:
        (path.parent / "out/shaft.step").rename(path)


def similarity(s, i):
    require(s.isValid() and len(s.Solids()) == 1)
    if i < 3:
        s = s.translate((0, 0, -s.BoundingBox().zmin))
    ref = reference(i)
    overlap = ref.intersect(s).Volume()
    return min(1.0, overlap / (ref.Volume() + s.Volume() - overlap))


@lru_cache
def build(i, arm, raw):
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "part.step"
        (query if arm == "CadQuery" else proof)(json.loads(raw), i < 3, file)
        (s,) = cq.importers.importStep(str(file)).vals()
        return similarity(s, i), s


def decode(reply):
    text = reply.strip()
    if text.startswith(("```json\n", "```\n")) and text.endswith("```"):
        text = text.split("\n", 1)[1][:-3]
    return json.loads(text)


def replay():
    results = {}
    for r in map(json.loads, (HERE / "runs.jsonl").read_text().splitlines()):
        arm = r["arm"]
        key = (r["alias"], arm, r["trial"])
        require(
            key not in results
            and hashlib.sha256(prompt(arm).encode()).hexdigest() == r["prompt_sha256"]
        )
        try:
            answers = decode(r["reply"])
            require(type(answers) == list and len(answers) == 6)
        except ValueError:
            answers = [None] * 6
        scores = []
        for i, obj in enumerate(answers):
            try:
                score, _ = build(i, arm, json.dumps(obj, sort_keys=True))
            except (ValueError, IndexError, TypeError, SyntaxError):
                score = 0.0
            scores.append(score)
        results[key] = (scores, r["output_tokens"])
    require(
        set(results) == {(m, a, j) for m in MODELS for a in FORMATS for j in range(3)}
    )
    return results


def summary(results):
    lines = [
        "| Model | Backend | Pass@1 | Pass@3 | Mean IoU | Output tokens |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for m in MODELS:
        for a in FORMATS:
            rows = [results[m, a, j] for j in range(3)]
            first = sum(s >= 0.999999 for s in rows[0][0])
            best = sum(max(scores) >= 0.999999 for scores in zip(*(r[0] for r in rows)))
            mean = sum(sum(r[0]) for r in rows) / 18
            lines.append(
                f"| {m.title()} | {a} | {first}/6 | {best}/6 | {mean:.5f} | {sum(r[1] for r in rows):,} |"
            )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    require(similarity(reference(0).translate((1, 0, 0)), 0) < 0.999999)
    require(similarity(reference(4), 5) < 0.999999)
    print(summary(replay()), end="")
