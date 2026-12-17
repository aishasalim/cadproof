"""Measure the same adapter after successive edits, including a rejected edit."""

import os
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "target/release/cadproof"
EPS = 0.001


def measure(folder, case):
    def read(name):
        return cq.importers.importStep(
            str(folder / "mechanical" / (name + ".step"))
        ).val()

    tray, pcb, lid = map(read, ["enclosure", "board", "lid"])
    t, p, l = [s.BoundingBox() for s in (tray, pcb, lid)]
    wall, gap, stand, room = [
        case[k] for k in ("wall", "clearance", "standoff", "headroom")
    ]
    margin = 3 * wall + gap + 3.4
    errors = []

    def check(*pairs):
        for a, b in pairs:
            errors.append(abs(a - b))
            if not abs(a - b) <= EPS:
                raise AssertionError((folder, a, b))

    check(
        (t.xlen, 68 + 2 * margin),
        (t.ylen, 46 + 2 * margin),
        (p.xlen, 68),
        (p.ylen, 46),
        (t.center.x, p.center.x),
        (t.center.y, p.center.y),
        (p.zmin, t.zmin + wall + stand),
        (p.zlen, 1.6),
        (l.zmin, t.zmax),
        (l.zmin - p.zmax, room),
    )

    def holes(shape, count):
        points = []
        for face in shape.Faces():
            b = face.BoundingBox()
            if (
                face.geomType() == "CYLINDER"
                and max(abs(b.xlen - 3.4), abs(b.ylen - 3.4)) < EPS
            ):
                points.append((b.center.x, b.center.y))
        if len(points) != count:
            raise AssertionError(points)
        return points

    def match(points, targets):
        for x, y in points:
            u, v = min(targets, key=lambda a: (a[0] - x) ** 2 + (a[1] - y) ** 2)
            check((x, u), (y, v))
            targets.remove((u, v))

    board = holes(pcb, 4)
    match(board, [(p.xmin + x, p.ymin + y) for x in (5, 63) for y in (5, 41)])
    match(board + holes(lid, 4), holes(tray, 8))
    for i, y in enumerate((t.ymin, t.ymax)):
        c = read(f"component_{i}").BoundingBox()
        (opening,) = [
            w.BoundingBox()
            for f in tray.Faces()
            if f.BoundingBox().ylen < EPS and abs(f.BoundingBox().center.y - y) < EPS
            for w in f.innerWires()
        ]
        check(
            (c.center.x, p.xmin + 32.81),
            (c.zmin, p.zmax),
            (c.zlen, 9),
            (opening.center.x, c.center.x),
            (opening.center.z, c.center.z),
            (opening.xlen, c.xlen + 2 * gap),
            (opening.zlen, c.zlen + 2 * gap),
        )
    print(
        folder.name,
        round(t.xlen, 3),
        round(p.zmin, 3),
        "max error mm",
        max(errors),
        flush=True,
    )


def main():
    spec = ROOT / "examples/device.toml"
    case = tomllib.loads(spec.read_text())["case"]
    previous = None
    edits = [
        ("", None),
        ("clearance", 1.5),
        ("standoff", 8),
        ("wall", 2.4),
        ("headroom", 6),
        ("headroom", 6),
        ("headroom", 12),
        ("wall", 2),
        ("standoff", 5),
        ("clearance", 0.5),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for i, (key, value) in enumerate(edits):
            out = Path(tmp) / str(i)
            patch = Path(tmp) / "edit.toml"
            patch.write_text(f"[case]\n{key}={value}\n")
            args = (
                ["compile", spec, out]
                if previous is None
                else ["revise", previous, patch, out]
            )
            if i == 5:
                args.append("--fix")
            r = subprocess.run(
                [CLI, *args],
                env=dict(os.environ, CADPROOF_PYTHON=sys.executable),
                capture_output=True,
                check=False,
                timeout=120,
            )
            if r.returncode != (1 if i == 4 else 3):
                raise RuntimeError((i, r.stdout[-500:], r.stderr[-500:]))
            if i == 4:
                if list(out.rglob("*.step")) or not (out / "dimensions.svg").exists():
                    raise AssertionError("invalid revision")
                continue
            if key:
                case[key] = 10.6 if i == 5 else value
            data = (out / "electronics/board.kicad_pcb").read_bytes()
            if previous is None:
                original = data
            if data != original:
                raise AssertionError("PCB changed")
            measure(out, case)
            previous = out


if __name__ == "__main__":
    main()
