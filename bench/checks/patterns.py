"""Compare the default count/size checks with an explicit mounting pattern."""

import math
import subprocess
import tempfile
from pathlib import Path

import cadquery as cq
from cases import CLI, HERE


def fixtures():
    expected = [(-40, -25), (40, -25), (-40, 25), (40, 25)]
    yield "nominal", True, expected, 3.4
    yield "reverse", True, expected[::-1], 3.4
    yield "inside", True, [(x + 0.06, y + 0.07) for x, y in expected], 3.4
    yield "boundary", True, [(x + 0.06, y + 0.08) for x, y in expected], 3.4
    yield "missing", False, expected[:-1], 3.4
    yield "extra", False, [*expected, (0, 0)], 3.4
    yield "undersize", False, expected, 2.9
    yield "oversize", False, expected, 4.2
    yield "shift", False, [(x + 1, y) for x, y in expected], 3.4
    yield "wrong pitch", False, [(x * 0.95, y) for x, y in expected], 3.4
    yield "one moved", False, [*expected[:-1], (39, 25)], 3.4
    yield "diagonal", False, [(x + 0.08, y + 0.08) for x, y in expected], 3.4
    yield "outside", False, [(x + 0.101, y) for x, y in expected], 3.4
    angle = math.radians(1)
    yield (
        "rotated",
        False,
        [
            (
                x * math.cos(angle) - y * math.sin(angle),
                x * math.sin(angle) + y * math.cos(angle),
            )
            for x, y in expected
        ],
        3.4,
    )


def check(spec, part):
    result = subprocess.run(
        [CLI, "check", spec, part], capture_output=True, check=False, timeout=10
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr or result.stdout)
    return result.returncode == 0


def evaluate():
    pattern = HERE.parents[1] / "examples/pattern.toml"
    with tempfile.TemporaryDirectory() as tmp:
        plain = Path(tmp) / "plain.toml"
        plain.write_text(pattern.read_text().split("centers_xy")[0])
        rows = []
        for name, ok, points, diameter in fixtures():
            file = Path(tmp) / "plate.step"
            work = (
                cq.Workplane("XY")
                .box(90, 60, 3)
                .faces(">Z")
                .workplane()
                .pushPoints(points)
                .hole(diameter)
            )
            cq.exporters.export(work, str(file))
            a, b = check(plain, file), check(pattern, file)
            if b != ok:
                raise AssertionError((name, ok, b))
            rows.append((name, ok, a, b))
        return rows


if __name__ == "__main__":
    for row in evaluate():
        print(row)
