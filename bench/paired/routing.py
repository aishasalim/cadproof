"""End-to-end routing probes. Independent connectivity check for our generated
two-header Manhattan fixtures. Does not inspect pours or substitute for KiCad DRC."""

import collections
import itertools
import json
import math
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from kiutils.board import Board

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "target/release/cadproof"
LAYERS = {"F.Cu", "B.Cu"}


def require(test, why):
    if not test:
        raise ValueError(why)


def gap(a, b):
    # Exact distance between the centerlines of two axis-aligned traces, pads
    # (points) or rectangular keepouts, minus circular trace/pad radii.
    dx = max(a[0] - b[2], b[0] - a[2], 0)
    dy = max(a[1] - b[3], b[1] - a[3], 0)
    return math.hypot(dx, dy) - a[4] - b[4]


def inspect(board, pins, blocks, clearance):
    objects = []
    expected = {k: list(v) for k, v in pins.items()}

    def point(p, r, n):
        return (p[0], p[1], p[0], p[1], r, LAYERS, n)

    for footprint in board.footprints:
        for pad in footprint.pads:
            p = (
                round(footprint.position.X + pad.position.X, 6),
                round(footprint.position.Y + pad.position.Y, 6),
            )
            expected[pad.net.number].remove(p)
            objects.append(point(p, pad.size.X / 2, pad.net.number))
    require(not any(expected.values()), "missing pin")
    length = 0
    vias = 0
    for t in board.traceItems:
        if t.__class__.__name__ == "Via":
            vias += 1
            require(set(t.layers) == LAYERS, "bad via")
            objects.append(point((t.position.X, t.position.Y), t.size / 2, t.net))
        else:
            x, y = t.start.X, t.start.Y
            a, b = t.end.X, t.end.Y
            require(x == a or y == b, "non-Manhattan segment")
            length += math.hypot(x - a, y - b)
            objects.append(
                (
                    min(x, a),
                    min(y, b),
                    max(x, a),
                    max(y, b),
                    t.width / 2,
                    {t.layer},
                    t.net,
                )
            )
    edges = collections.defaultdict(set)
    for i, o in enumerate(objects):
        require(o[6] in pins, "unknown net")
        for block in blocks:
            require(gap(o, block) >= clearance - 1e-6, "keepout")
        for j in range(i):
            other = objects[j]
            if o[5].isdisjoint(other[5]):
                continue
            distance = gap(o, other)
            if o[6] != other[6]:
                require(distance >= clearance - 1e-6, "short or clearance")
            elif distance < 1e-6:
                edges[i].add(j)
                edges[j].add(i)
    for net in pins:
        nodes = {i for i, o in enumerate(objects) if o[6] == net}
        stack = [min(nodes)]
        seen = set()
        while stack:
            i = stack.pop()
            if i in seen:
                continue
            seen.add(i)
            stack.extend(edges[i] - seen)
        require(nodes == seen, "disconnect")
    return round(length, 3), vias


def permutations():
    for i, order in enumerate(itertools.permutations("ABCD")):
        spec = f"""kind="pcb"
width=48
height=36
thickness=1.6
headers=[
 {{reference="J1",at=[17,4],pitch=2.54,nets=["A","B","C","D"]}},
 {{reference="J2",at=[17,32],pitch=2.54,nets={json.dumps(order)}}}
]
keepouts=[[16,14,12,8]]
autoroute={{width=0.25,clearance=0.25}}
"""
        pins = {
            j + 1: [(17 + 2.54 * j, 32), (17 + 2.54 * order.index(n), 4)]
            for j, n in enumerate("ABCD")
        }
        yield "".join(order), spec, pins, [(16, 14, 28, 22, 0)]
    yield (
        "crossing",
        (ROOT / "examples/crossing.toml").read_text(),
        {1: [(15, 28.8), (15, 1.2)], 2: [(1.2, 15), (28.8, 15)], 3: [(5, 25), (25, 5)]},
        [],
    )


def main():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / "board.toml"
        rows = []
        for name, spec, pins, blocks in permutations():
            source.write_text(spec)
            times = []
            states = []
            for i in range(3):
                out = folder / f"{name}-{i}"
                start = time.perf_counter()
                run = subprocess.run(
                    [CLI, "design", source, out],
                    capture_output=True,
                    check=False,
                    text=True,
                    timeout=30,
                )
                times.append(round((time.perf_counter() - start) * 1000, 2))
                if run.returncode == 2 and (
                    "no path" in run.stderr or "via overlaps" in run.stderr
                ):
                    states.append(run.stderr.strip())
                    continue
                require(run.returncode == 3, run.stderr or run.stdout)
                file = out / "board.kicad_pcb"
                states.append(file.read_bytes())
                board = Board().from_file(str(file))
                length, vias = inspect(board, pins, blocks, 0.25)
                if name == "crossing":
                    require(vias > 0, "missing via")
            require(len(set(states)) == 1, "nondeterministic layout")
            result = {
                "case": name,
                "median_ms": statistics.median(times),
                "runs_ms": times,
            }
            if isinstance(states[0], str):
                result.update(outcome="unrouted", reason=states[0])
            else:
                result.update(outcome="connected", length_mm=length, vias=vias)
            rows.append(result)
        # Negative controls prove that a disconnected route and a layer short
        # fail the verifier even when the original file parsed successfully.
        for kind in ("disconnect", "short"):
            broken = Board().from_file(str(file))
            if kind == "disconnect":
                broken.traceItems = [
                    item
                    for item in broken.traceItems
                    if item.__class__.__name__ != "Via"
                ]
            else:
                broken.traceItems[1].layer = broken.traceItems[0].layer
            try:
                inspect(broken, pins, blocks, 0.25)
            except ValueError as e:
                if kind not in str(e):
                    raise
            else:
                raise AssertionError("missed " + kind)
        print(json.dumps(rows, indent=2))
        require(
            len(rows) == 25 and all(row["outcome"] == "connected" for row in rows),
            "routing regression",
        )


if __name__ == "__main__":
    main()
