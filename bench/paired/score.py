"""Offline replay against a release build. No provider credentials or model calls."""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import cadquery as cq
from kiutils.board import Board
from tasks import TASKS, batches, question_for

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "target/release/cadproof"


class Invalid(ValueError):
    pass


def compare(a, b):
    if type(b) in (float, int):
        return (
            type(a) in (float, int)
            and math.isfinite(a)
            and math.isclose(a, b, rel_tol=0.001, abs_tol=1e-6)
        )
    if isinstance(b, list):
        return (
            isinstance(a, list)
            and len(a) == len(b)
            and all(compare(x, y) for x, y in zip(a, b))
        )
    return a == b


def parse(text):
    def unique(items):
        if len({k for k, v in items}) != len(items):
            raise Invalid("duplicate key")
        return dict(items)

    try:
        obj = json.loads(
            text.strip()
            .removeprefix("```json")
            .removeprefix("```")
            .removesuffix("```"),
            object_pairs_hook=unique,
        )
    except (ValueError, RecursionError):
        return None
    return obj if isinstance(obj, dict) else None


def validate(k, vals):
    # Each adapter accepts only bounded literals, never paths, code or arbitrary TOML.
    if not isinstance(vals, list):
        raise Invalid("format")

    def num(x, lo=0.001, hi=10000):
        if type(x) not in (int, float) or not lo <= x <= hi:
            raise Invalid("numeric input")

    def tag(x, pattern):
        if type(x) != str or not re.fullmatch(pattern, x):
            raise Invalid("string input")

    if k == "S":
        if not 1 <= len(vals) <= 6:
            raise Invalid("step count")
        for pair in vals:
            if type(pair) != list or len(pair) != 2:
                raise Invalid("step shape")
            for x in pair:
                num(x, 0.1, 500)
        return
    if len(vals) != {"P": 6, "K": 6, "T": 5, "F": 3, "B": 6}[k]:
        raise Invalid("arity")
    for i, x in enumerate(vals):
        if (k, i) == ("P", 3):
            tag(x, "M(3|4|5|6|8|10|12|16|20)")
        elif (k, i) == ("F", 1):
            tag(x, "H(6|7|8|9|11)")
        elif (k, i) == ("F", 2):
            tag(x, "[dfghknp](6|7|8|9|11)")
        elif (k, i) == ("B", 0):
            tag(x, "cantilever|simply_supported")
        elif (k, i) == ("T", 0):
            num(x, -273.15, 500)
        elif (k, i) == ("K", 5):
            num(x, 1, 64)
            if x != int(x):
                raise Invalid("pin count")
        else:
            num(x)


def run(folder, cmd, text, *args):
    source = folder / "input.toml"
    source.write_text(text)
    result = subprocess.run(
        [CLI, cmd, source, *args],
        cwd=folder,
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
        env=dict(os.environ, CADPROOF_PYTHON=sys.executable),
    )
    if result.returncode == 2:
        if cmd == "plate" and "geometric separation" in result.stderr:
            return "reject"
        if (
            cmd in ("plate", "check")
            or "invalid track" in result.stderr
            or "header crosses edge" in result.stderr
            or "invalid header" in result.stderr
            or "invalid board" in result.stderr
        ):
            raise Invalid("engine rejected")
        raise RuntimeError(result.stderr)
    if result.returncode not in (0, 1, 3):
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


def solid(file):
    parts = cq.importers.importStep(str(file)).vals()
    if len(parts) != 1 or len(parts[0].Solids()) != 1 or not parts[0].isValid():
        raise Invalid("invalid geometry")
    return parts[0]


def measure_plate(file):
    s = solid(file)
    b = s.BoundingBox()
    holes = [face for face in s.Faces() if face.geomType() == "CYLINDER"]
    if len(holes) != 4:
        raise Invalid("hole count")
    boxes = [face.BoundingBox() for face in holes]
    x = max(r.center.x for r in boxes)
    y = max(r.center.y for r in boxes)
    d = boxes[0].xlen
    for a in (-x, x):
        for c in (-y, y):
            if not any(
                all(
                    abs(v) < 1e-5
                    for v in (
                        r.center.x - a,
                        r.center.y - c,
                        r.xlen - d,
                        r.ylen - d,
                        r.zlen - b.zlen,
                    )
                )
                for r in boxes
            ):
                raise Invalid("hole pattern")
    if not math.isclose(
        s.Volume(), (b.xlen * b.ylen - math.pi * d * d) * b.zlen, rel_tol=1e-6
    ):
        raise Invalid("plate volume")
    return [b.xlen, b.ylen, b.zlen, d, 2 * x, 2 * y]


@lru_cache(maxsize=512)
def solve(k, serialized):
    vals = json.loads(serialized)
    validate(k, vals)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if k == "P":
            w, h, t, s, x, y = vals
            file = folder / "part.step"
            r = run(
                folder,
                "plate",
                f'width={w}\nheight={h}\nthickness={t}\nscrew="{s}"\npitch=[{x},{y}]',
                file,
            )
            if r == "reject":
                return ["reject"]
            return measure_plate(file)
        if k == "K":
            w, h, x, y, p, n = vals
            out = folder / "board"
            nets = json.dumps([f"N{i}" for i in range(int(n))])
            run(
                folder,
                "design",
                f'kind="pcb"\nwidth={w}\nheight={h}\nthickness=1.6\nheaders=[{{reference="J1",at=[{x},{y}],pitch={p},nets={nets}}}]',
                out,
            )
            board = Board().from_file(str(out / "board.kicad_pcb"))
            (edge,) = board.graphicItems
            (header,) = board.footprints

            def pos(pad):
                return [
                    header.position.X + pad.position.X,
                    header.position.Y + pad.position.Y,
                ]

            return [
                edge.end.X - edge.start.X,
                edge.end.Y - edge.start.Y,
                len(header.pads),
                *pos(header.pads[0]),
                *pos(header.pads[-1]),
            ]
        if k == "S":
            out = folder / "shaft"
            run(folder, "design", f'kind="shaft"\nsteps={serialized}', out)
            s = solid(out / "shaft.step")
            b = s.BoundingBox()
            return [b.zlen, b.xlen, s.Volume()]
        section, fields, extra, keys = {
            "T": (
                "thermal",
                "ambient_c power_w resistance_k_w capacity_j_k seconds",
                "max_c=100",
                "steady_c transient_c",
            ),
            "B": (
                "beam",
                "support length load_n width height e_gpa",
                "yield_mpa=300\nsafety_factor=2",
                "stress_mpa deflection_mm",
            ),
            "F": (
                "fit",
                "diameter hole shaft",
                'want="clearance"',
                "min_clearance_um max_clearance_um",
            ),
        }[k]
        args = "\n".join(
            f"{key}={json.dumps(value)}" for key, value in zip(fields.split(), vals)
        )
        result = run(
            folder,
            "check",
            f'[project]\nname="bench"\n[[{section}]]\nname="task"\n{extra}\n{args}',
        )
        return [result["checks"][0]["values"][key] for key in keys.split()]


def score(data):
    rows = []
    seen = set()
    for r in data:
        trial = r["trial"]
        ids = r["ids"]
        mode = r["mode"]
        if mode not in {"direct", "cadproof"} or (
            ids not in list(batches(trial)) and not (len(ids) == 1 and ids[0] in TASKS)
        ):
            raise ValueError("unknown task batch")
        if (
            hashlib.sha256(
                question_for(ids, mode, r.get("example", False)).encode()
            ).hexdigest()
            != r["prompt_hash"]
        ):
            raise ValueError("recorded prompt does not match benchmark")
        answers = parse(r["reply"])
        for task in ids:
            key = (r["alias"], trial, task, mode)
            if key in seen:
                raise ValueError("duplicate result")
            seen.add(key)
            _, inputs, gold = TASKS[task]
            got = None
            why = "pass"
            if answers is None:
                why = "invalid batch"
            elif task not in answers:
                why = "missing ID"
            elif mode == "direct":
                got = answers[task]
            else:
                v = answers[task]
                try:
                    got = solve(task[0], json.dumps(v, allow_nan=False))
                    if not compare(v, inputs):
                        why = "input mismatch"
                except Invalid as exc:
                    why = str(exc)
                except (ValueError, OverflowError):
                    why = "invalid number"
            if why == "pass" and not compare(got, gold):
                why = "answer mismatch"
            rows.append(
                {
                    "alias": r["alias"],
                    "trial": trial,
                    "task": task,
                    "mode": mode,
                    "expected": gold,
                    "actual": got,
                    "outcome": why,
                }
            )
    return rows


def verify():
    for task, (_, inputs, gold) in TASKS.items():
        val = solve(task[0], json.dumps(inputs))
        if not compare(val, gold):
            raise ValueError((task, val, gold))
    print(f"Verified {len(TASKS)} reference cases")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("logs", type=Path, nargs="*")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    verify()
    if args.logs:
        data = [
            json.loads(line) for p in args.logs for line in p.read_text().splitlines()
        ]
        rows = score(data)
        for alias in sorted({r["alias"] for r in rows}):
            for mode in ("direct", "cadproof"):
                subset = [r for r in rows if r["alias"] == alias and r["mode"] == mode]
                print(
                    alias,
                    mode,
                    sum(r["outcome"] == "pass" for r in subset),
                    "/",
                    len(subset),
                )
        if args.out:
            args.out.write_text("".join(json.dumps(r) + "\n" for r in rows))
