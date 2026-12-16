"""Integration checks for device compilation. Requires the hardware environment."""

import csv
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[1]
cli = root / "target/release/cadproof"
os.environ.setdefault("CADPROOF_PYTHON", sys.executable)


def run(*args, code=3):
    p = subprocess.run(
        [cli, *args], capture_output=True, text=True, timeout=120, cwd=root
    )
    assert p.returncode == code, (p.returncode, p.stderr, p.stdout[:160])
    return json.loads(p.stdout)


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    first = folder / "original"
    prev = run("compile", "examples/device.toml", first)
    assert prev["routing"]["segments"] > 0
    assert prev["checks"][0]["values"]["steady_c"] == 45
    assert prev["checks"][1]["pass"]
    assert prev["cost"]["lowest_cost"] == "Stock B"
    v = prev["geometry"]["volume_mm3"]
    price = 7 + (v["enclosure"] + v["lid"]) * 1.25 * 21 / 1e6
    assert math.isclose(prev["cost"]["options"][0]["each"], price)
    ElementTree.parse(first / "electronics/routing.svg")
    assert all(
        len(row) == 3
        for row in csv.reader((first / "bom.csv").read_text().splitlines())
    )
    assert (first / "mechanical/assembly.step").exists()
    assert (first / "ASSEMBLY.md").exists()
    bad = run("revise", first, "examples/revise.toml", folder / "bad", code=1)
    assert bad["issues"][0]["minimum_mm"] == 9.6
    ElementTree.parse(folder / "bad/dimensions.svg")
    fixed = run("revise", first, "examples/revise.toml", folder / "fixed", "--fix")
    assert fixed["fixes"][0]["actual_mm"] == 6
    assert len(fixed["changes"]) == 2
    assert run("diff", first, folder / "fixed", code=0)["changes"] == fixed["changes"]
    hit = run("design", "examples/motion.toml", folder / "motion", code=1)
    assert hit["sample"] == 2 and (folder / "motion/collision.png").exists()
    assert math.isclose(
        hit["collisions"][0]["volume_mm3"], (20 * 60 - 4 * math.pi * 1.7**2) * 3
    )
    patch = folder / "module.toml"
    patch.write_text('modules=[{part="wroom32e",at=[34,23],height=4}]')
    module = run("revise", first, patch, folder / "module")
    assert math.isclose(module["geometry"]["volume_mm3"]["module_0"], 18 * 25.5 * 4)
    print(
        "Device, BOM, pricing, thermal, memory, repair, interference and module checks passed"
    )
