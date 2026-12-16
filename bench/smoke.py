"""50 deterministic CLI cases, no model access or API keys required."""

import json, math, os, subprocess, sys, tempfile, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

root = Path(__file__).resolve().parents[1]
exe = root / "target/release/cadproof"
os.environ.setdefault("CADPROOF_PYTHON", sys.executable)


def run(*args, expected=0):
    result = subprocess.run(
        [exe, *args], cwd=root, capture_output=True, text=True, timeout=120
    )
    if result.returncode != expected:
        raise AssertionError(
            (args, result.returncode, result.stderr, result.stdout[:300])
        )
    return result.stdout if expected == 0 or expected == 3 else result.stderr


def sample(case):
    name, body = case
    t = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        body(folder)
    return name, round((time.perf_counter() - t) * 1000)


def plate(tmp, i):
    spec = tmp / "plate.toml"
    spec.write_text(f'width={60 + i}\nheight=50\nscrew="M3"\nthickness=2\ninset=6')
    file = tmp / "a.step"
    run("plate", spec, file)
    holes = json.loads(run("inspect", file))
    assert len(holes) == 4 and all(
        h["diameter_mm"] == 3.4 and abs(h["origin_mm"][0]) == 24 + i / 2 for h in holes
    )


def fit(tmp, i):
    spec = tmp / "fit.toml"
    spec.write_text(f"""[project]
name="fit"
[[fit]]
name="bearing"
diameter={i * 5 + 5}
hole="H7"
shaft="g6"
want="clearance" """)
    result = json.loads(run("check", spec, expected=3))
    assert result["checks"][0]["values"]["min_clearance_um"] > 0


def board(tmp, i):
    spec = tmp / "pcb.toml"
    spec.write_text(
        f'kind="pcb"\nwidth={80 + i}\nheight=60\nthickness=1.6\nholes=[[4,6,3.4],[74,52,3.4]]'
    )
    run("design", spec, tmp / "board", expected=3)
    spec.write_text(
        'kind="backplate"\nboard="board/board.kicad_pcb"\nscrew="M3"\nthickness=3'
    )
    report = json.loads(run("design", spec, tmp / "base"))
    assert report["centers_mm"] == [[-36 - i / 2, -24], [34 - i / 2, 22]]


def reject(tmp, i):
    spec = tmp / "bad.toml"
    spec.write_text(
        f'kind="plate"\nsize=[40,30,2]\nfeatures=[{{op="hole",at=[10,10],screw="M3",diameter={4 + i}}}]'
    )
    assert "ISO 273" in run("design", spec, tmp / "bad", expected=2)
    assert not (tmp / "bad").exists()


def generate(tmp, kind, params):
    spec = tmp / "input.toml"
    out = tmp / "out"
    if kind in ("enclosure", "bracket"):
        spec = root / (
            "examples/case.toml" if kind == "enclosure" else "examples/bracket.toml"
        )
    else:
        spec.write_text(f'kind="{kind}"\n' + params)
    report = json.loads(
        run(
            "fix" if "diameter=3}" in params else "design",
            spec,
            out,
            expected=3 if kind == "enclosure" else 0,
        )
    )
    assert (out / "preview.png").stat().st_size > 500
    assert (out / "bom.csv").exists()
    for name, v in report["volume_mm3"].items():
        assert (
            (out / (name + ".step")).exists()
            and (out / (name + ".stl")).exists()
            and v > 0
        )
    if kind == "plate":
        assert len(report["fixes"]) == 1
        assert math.isclose(
            report["volume_mm3"]["plate"], (1200 - math.pi * 1.7**2) * 2
        )
        run("design", out / "design.toml", tmp / "replay")
    if kind == "shaft":
        assert math.isclose(
            report["volume_mm3"]["shaft"],
            math.pi
            * (
                (36 * 20 + 16 * 15)
                if "12,20" in params
                else (25 * 8 + 100 * 4 + 56.25 * 8)
            ),
        )
    if kind == "assembly":
        spec.write_text(spec.read_text().replace("200,0,0", "0,0,0"))
        assert "collisions" in run("design", spec, tmp / "fail", expected=2)


cases = [
    (func.__name__ + str(i), lambda tmp, f=func, i=i: f(tmp, i))
    for func in (plate, fit, board, reject)
    for i in range(10)
]
file = (root / "examples/backplate.step").as_posix()
for kind, params in [
    (
        "plate",
        'size=[40,30,2]\nfeatures=[{op="hole",at=[10,10],screw="M3",diameter=3}]',
    ),
    ("bracket", ""),
    ("enclosure", ""),
    ("shaft", "steps=[[12,20],[8,15]]"),
    ("fastener", 'screw="M3"\nlength=16\nhead=[6,3]'),
    ("bearing_mount", "size=[40,40,8]\nbore=22"),
    ("gear", "teeth=16\nmodule=1.5\nbore=5\nthickness=4"),
    (
        "assembly",
        f'parts=[{{name="a",file="{file}",at=[0,0,0]}},{{name="b",file="{file}",at=[200,0,0]}}]',
    ),
    ("shaft", "steps=[[10,8],[20,4],[15,8]]"),
    ("bearing_mount", "size=[30,30,7]\nbore=14"),
]:
    cases.append(
        (kind + str(len(cases)), lambda tmp, k=kind, p=params: generate(tmp, k, p))
    )
with ThreadPoolExecutor(max_workers=3) as pool:
    times = dict(pool.map(sample, cases))
print(json.dumps({"passed": len(times), "elapsed_ms": times}))
