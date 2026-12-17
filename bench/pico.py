"""Rebuild a Pico case through 15 edits. Use --synthetic for offline CI."""

import argparse
import csv
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import tomllib
from collections import Counter
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "target/release/cadproof"
CENTERS = [(4.8, 2), (4.8, 49), (16.2, 2), (16.2, 49)]
EDITS = [
    "wall=2.3",
    "standoff=5",
    "clearance=1.9",
    "headroom=5",
    "opening_width=13",
    "opening_offset=0.5",
    "lid_thickness=2.4",
    "opening_height=7.5",
    "wall=2.1",
    "standoff=4",
    "opening_offset=0",
    "opening_width=11",
    "headroom=4.5",
    "clearance=1.6",
    "lid_thickness=2",
]
BAD = {
    "wall=0.9": "minimum_sections",
    "headroom=2": "lid_gap",
    "clearance=3": "plug_reach",
    "opening_width=8": "plug_vs_enclosure",
    "opening_offset=2": "plug_vs_enclosure",
    "opening_height=3": "plug_vs_enclosure",
    "clearance=0.8\nopening_width=5": "board_vs_enclosure",
}


def ensure(ok, what):
    if not ok:
        raise AssertionError(what)


def run(*args, code=3):
    p = subprocess.run(
        [CLI, *args],
        cwd=ROOT,
        env=dict(os.environ, CADPROOF_PYTHON=sys.executable),
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    ensure(p.returncode == code, (args, p.returncode, p.stderr, p.stdout[-800:]))
    return json.loads(p.stdout) if code != 2 else p.stderr


def synthetic(folder):
    pcb = (
        cq.Workplane("XY")
        .box(21, 51, 1, centered=False)
        .faces(">Z")
        .workplane()
        .pushPoints(CENTERS)
        .hole(2.1)
    )
    port = cq.Solid.makeBox(7, 4, 2.73, (7, 48.3, 1))
    file = folder / "test.step"
    cq.exporters.export(cq.Compound.makeCompound([pcb.val(), port]), str(file))
    spec = folder / "fixture.toml"
    text = (ROOT / "examples/pico.toml").read_text()
    sha = tomllib.loads(text)["requirements"]["sha256"]
    spec.write_text(
        text.replace("../target/pico.step", "test.step")
        .replace("rotate_x = 90", "rotate_x = 0")
        .replace(sha, hashlib.sha256(file.read_bytes()).hexdigest())
    )
    return spec


def mesh_check(file):
    data = file.read_bytes()
    edges = Counter()
    count = struct.unpack_from("<I", data, 80)[0]
    ensure(count and len(data) == 84 + 50 * count, "unexpected binary STL size")
    for values in struct.iter_unpack("<12fH", data[84:]):
        a, b, c = values[3:6], values[6:9], values[9:12]
        ensure(min(a[2], b[2], c[2]) >= -1e-5, "geometry below print bed")
        for x, y in [(a, b), (b, c), (c, a)]:
            ensure(x != y, "collapsed edge")
            edges[x, y] += 1
    ensure(
        all(n == 1 and edges[y, x] == 1 for (x, y), n in edges.items()),
        "unpaired mesh edges",
    )


def verify(out, report, expected):
    data = tomllib.loads((out / "design.toml").read_text())
    ensure(data == expected, "a prior setting changed")
    ensure(
        report["verdict"] == "incomplete"
        and all(c["pass"] for c in report["checks"])
        and len(report["checks"]) == 14,
        report,
    )
    ensure(
        report["mounts_xy_mm"] == [list(pair) for pair in CENTERS], "unexpected mounts"
    )
    for name in ("lid", "enclosure"):
        mesh_check(out / (name + ".stl"))
    tray = cq.importers.importStep(str(out / "enclosure.step")).val()
    lid = cq.importers.importStep(str(out / "lid.step")).val()
    ensure(lid.isValid() and tray.isValid(), "invalid solid")
    origin = data["wall"] + data["clearance"]
    z = data["wall"] + data["standoff"]
    ensure(
        abs(lid.BoundingBox().zmin - z - 1 - data["headroom"]) < 1e-5,
        "wrong lid height",
    )
    for x, y in CENTERS:
        # Point probes in each mounting bore and in the surrounding post.
        x += origin
        y += origin
        ensure(
            not tray.isInside((x, y, z - 1)) and tray.isInside((x + 1.5, y, z - 1)),
            "post shifted",
        )
    print(out.name, "14 checks OK", flush=True)


def main(folder, offline):
    spec = synthetic(folder) if offline else ROOT / "examples/pico.toml"
    expected = tomllib.loads(spec.read_text())
    expected["board"] = str((spec.parent / expected["board"]).resolve())
    last = folder / "initial"
    verify(last, run("design", spec, last), expected)
    patch = folder / "patch.toml"
    for i, edit in enumerate(EDITS[:1] if offline else EDITS, 1):
        out = folder / f"revision-{i:02}"
        patch.write_text(edit)
        expected.update(tomllib.loads(edit))
        verify(out, run("revise", last, patch, out), expected)
        last = out
    negatives(folder, last, offline)
    if not offline:
        summary(folder, folder, folder / "results.csv")


def summary(history, failures, path):
    with path.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "build",
                "edit",
                "verdict",
                "passed",
                "failed_checks",
                "lid_gap_mm",
                "plug_recess_mm",
            ]
        )
        steps = [(history / "initial", "base")]
        steps.extend(
            (history / f"revision-{i:02}", edit) for i, edit in enumerate(EDITS, 1)
        )
        steps.extend(
            (failures / f"failure-{i}", edit.replace("\n", ", "))
            for i, edit in enumerate(BAD)
        )
        for out, edit in steps:
            r = json.loads((out / "verification.json").read_text())
            c = {x["name"]: x for x in r["checks"]}
            writer.writerow(
                [
                    out.name,
                    edit,
                    r["verdict"],
                    sum(x["pass"] for x in c.values()),
                    " ".join(k for k, v in c.items() if not v["pass"]),
                    round(c["lid_gap"]["values"]["actual_mm"], 4),
                    round(c["plug_reach"]["values"]["recess_mm"], 4),
                ]
            )


def negatives(folder, last, offline):
    patch = folder / "patch.toml"
    saved = (last / "design.toml").read_bytes()
    for i, (edit, reason) in enumerate(BAD.items()):
        out = folder / f"failure-{i}"
        patch.write_text(edit)
        report = run("revise", last, patch, out, code=1)
        ensure(
            any(c["name"] == reason and not c["pass"] for c in report["checks"]), report
        )
        ensure(
            not list(out.glob("*.stl")) and not list(out.glob("*.step")),
            "failed geometry exported",
        )
        if "_vs_" in reason:
            ensure((out / "collision.png").is_file(), "missing collision annotation")
        print(edit, reason, "rejected", flush=True)
    for change in ["[requirements]\nmin_wall=0.1", 'board="different.step"']:
        patch.write_text(change)
        ensure(
            "locked" in run("revise", last, patch, folder / "bypass", code=2),
            "requirements unlocked",
        )
    ensure(saved == (last / "design.toml").read_bytes(), "previous build changed")
    if offline:
        (folder / "test.step").write_bytes(b"changed")
        patch.write_text("wall=2")
        ensure(
            "SHA-256" in run("revise", last, patch, folder / "changed", code=2),
            "source drift",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir()
        main(args.out.resolve(), args.synthetic)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            main(Path(tmp), args.synthetic)
