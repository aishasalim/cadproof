"""Optional CAD backend. Receives data only, never executable user expressions."""

import csv
import json
import math
from pathlib import Path
import re
import sys

try:
    import cadquery as cq
    from PIL import Image, ImageDraw
except ImportError as exc:
    sys.exit(f"{exc}. Install hardware requirements and set CADPROOF_PYTHON.")


def require(test, message):
    if not test:
        raise ValueError(message)


def fields(obj, allowed):
    unknown = obj.keys() - set(allowed.split())
    require(not unknown, f"unsupported fields: {sorted(unknown)}")


def number(x, minimum=0.001):
    require(
        type(x) in (int, float) and minimum <= x <= 100000, f"invalid dimension {x}"
    )
    return x


def dims(xs, n, minimum=0.001):
    require(len(xs) == n, f"expected {n} dimensions")
    return [number(v, minimum) for v in xs]


def box(w, h, t, x=0, y=0, z=0):
    return cq.Solid.makeBox(*dims([w, h, t], 3), (x, y, z))


def cyl(d, t, x=0, y=0, z=0):
    return cq.Solid.makeCylinder(number(d) / 2, number(t), (x, y, z))


def drill(s, d, x, y):
    bb = s.BoundingBox()
    return s.cut(cyl(d, bb.zlen + 2, x, y, bb.zmin - 1))


def shape_ok(s, name):
    require(
        len(s.Solids()) == 1 and s.isValid() and s.Volume() > 0,
        f"invalid or disconnected solid: {name}",
    )


def gear(p):
    # Involute flank sampled from the base circle to the addendum.
    n = p["teeth"]
    require(type(n) == int and 12 <= n <= 200, "teeth must be 12..200")
    m = number(p["module"])
    r = m * n / 2
    base = r * math.cos(math.radians(20))
    root = r - 1.25 * m
    tip = r + m
    require(p["bore"] < 2 * root, "bore exceeds root circle")
    half = (math.pi * m / 2 - number(p.get("backlash", 0), 0)) / (2 * r)

    def inv(rad):
        a = math.acos(min(1, base / rad))
        return math.tan(a) - a

    def ang(rad):
        return half + inv(r) - inv(rad)

    require(ang(tip) > 0 and ang(root) < math.pi / n, "invalid tooth thickness")
    pts = []

    def add(rad, phi):
        pts.append((rad * math.cos(phi), rad * math.sin(phi)))

    for i in range(n):
        a = math.tau * i / n
        lo = max(base, root)
        if root < lo:
            add(root, a - ang(lo))
        for j in range(9):
            rad = lo + (tip - lo) * j / 8
            add(rad, a - ang(rad))
        add(tip, a)
        for j in reversed(range(9)):
            rad = lo + (tip - lo) * j / 8
            add(rad, a + ang(rad))
        if root < lo:
            add(root, a + ang(lo))
        add(root, a + math.pi / n)
    s = cq.Workplane("XY").polyline(pts).close().extrude(number(p["thickness"])).val()
    return drill(s, p["bore"], 0, 0)


def part(p, d):
    kind = p["kind"]
    options = {
        "plate": "size features",
        "bearing_mount": "size bore features",
        "bracket": "size wall rib features",
        "gear": "teeth module bore backlash thickness",
        "shaft": "steps",
        "fastener": "screw head length",
    }
    require(kind in options, f"unknown kind {kind}")
    fields(p, "kind " + options[kind])
    if kind == "gear":
        return gear(p)
    if kind == "shaft":
        z = 0
        s = None
        require(1 <= len(p["steps"]) <= 64, "expected 1..64 shaft steps")
        for step in p["steps"]:
            diameter, t = dims(step, 2)
            section = cyl(diameter, t, z=z)
            s = section if s is None else s.fuse(section)
            z += t
        return s.clean()
    if kind == "fastener":
        head, t = dims(p["head"], 2)
        nominal = int(p["screw"][1:])
        require(head > nominal and d, "invalid screw or head")
        return cyl(nominal, p["length"]).fuse(cyl(head, t, z=p["length"]))
    w, h, t = dims(p["size"], 3)
    if kind == "bracket":
        wall = number(p["wall"])
        require(wall < min(h, t), "wall exceeds leg")
        s = box(w, h, wall).fuse(box(w, wall, t - wall, y=h - wall, z=wall))
        if "rib" in p:
            rib = number(p["rib"])
            require(rib < w, "rib exceeds width")
            web = (
                cq.Workplane("YZ", origin=((w - rib) / 2, 0, 0))
                .polyline([(0, wall), (h - wall, wall), (h - wall, t)])
                .close()
                .extrude(rib)
                .val()
            )
            s = s.fuse(web)
        t = wall
    else:
        s = box(w, h, t)
    if kind == "bearing_mount":
        require(number(p["bore"]) < min(w, h), "bore exceeds mount")
        s = drill(s, p["bore"], w / 2, h / 2)
    require(len(p.get("features", [])) <= 128, "too many features")
    for f in p.get("features", []):
        op = f["op"]
        x, y = dims(f["at"], 2)
        if op == "pocket":
            fields(f, "op at size")
            a, b, depth = dims(f["size"], 3)
            require(x + a < w and y + b < h and depth < t, "pocket exceeds base")
            tool = box(a, b, depth + 1, x, y, t - depth)
            require(
                math.isclose(s.intersect(tool).Volume(), a * b * depth, abs_tol=1e-6),
                "pocket interference",
            )
            s = s.cut(tool)
        elif op in ("hole", "boss"):
            fields(f, "op at diameter " + ("height" if op == "boss" else "screw"))
            diameter = number(f["diameter"])
            require(
                min(x, y, w - x, h - y) > diameter / 2, "feature crosses plate edge"
            )
            if op == "boss":
                tool = cyl(diameter, f["height"], x, y, t)
                require(s.intersect(tool).Volume() < 1e-7, "boss interference")
                s = s.fuse(tool)
            else:
                require(
                    math.isclose(
                        s.intersect(cyl(diameter, t, x, y)).Volume(),
                        math.pi * diameter**2 * t / 4,
                        abs_tol=1e-6,
                    ),
                    "hole intersects existing cut",
                )
                s = drill(s, diameter, x, y)
        else:
            raise ValueError(f"unknown feature {op}")
    return s.clean()


def enclosure(p, b, d, notes, bom, req_minimum):
    fields(
        p,
        "kind board wall clearance standoff headroom screw lid components min_wall modules",
    )
    wall, gap, stand, head = dims(
        [p[k] for k in ("wall", "clearance", "standoff", "headroom")], 4
    )
    require(wall >= number(p.get("min_wall", 0), 0), "wall below specified minimum")
    require(d and b["holes"], "need screw and mounting holes")
    require(
        p.get("lid", "screws") in ("screws", "loose"), "lid must be screws or loose"
    )
    screw_lid = p.get("lid", "screws") == "screws"
    bw, bh, bt = b["width"], b["height"], b["thickness"]
    margin = wall + gap + (d + 2 * wall if screw_lid else 0)
    w, h = bw + 2 * margin, bh + 2 * margin
    z = wall + stand
    height = z + bt + head
    tray = box(w, h, height).cut(
        box(w - 2 * wall, h - 2 * wall, height, wall, wall, wall)
    )
    lid = box(w, h, wall, z=height)
    pcb = box(bw, bh, bt, margin, margin, z)
    outer = d + 2 * wall
    centers = []
    for x, y, drill_d in b["holes"]:
        require(drill_d >= req_minimum, "PCB drill below minimum screw clearance")
        x += margin
        y += margin
        require(
            min(x, y, w - x, h - y) > wall + outer / 2
            and all(math.hypot(x - a, y - c) > outer for a, c in centers),
            "standoff interference",
        )
        centers.append((x, y))
        post = cyl(outer, stand, x, y, wall)
        tray = drill(tray.fuse(post), d, x, y)
        pcb = drill(pcb, drill_d, x, y)
    bom.append(("PCB through bolt and nut " + p["screw"], len(centers), z + bt))
    if screw_lid:
        offset = wall + outer / 2 - wall / 4
        for x in (offset, w - offset):
            for y in (offset, h - offset):
                tray = drill(tray.fuse(cyl(outer, height - wall, x, y, wall)), d, x, y)
                lid = drill(lid, d, x, y)
        bom.append(("lid through bolt and nut " + p["screw"], 4, height + wall))
    bodies = {}
    remaining = list(b["components"])
    for i, c in enumerate(p.get("components", [])):
        fields(c, "reference size port offset")
        matches = [f for f in remaining if f["reference"] == c["reference"]]
        require(len(matches) == 1, "unknown or ambiguous component reference")
        f = matches[0]
        remaining.remove(f)
        a, bh2, t = dims(c["size"], 3)
        dx, dy = dims(c.get("offset", [0, 0]), 2, -100000)
        x, y, _ = f["at"]
        x += dx
        y += dy
        x += margin
        y += margin
        bottom = z + bt if f["layer"] == "F.Cu" else z - t
        bodies[f"component_{i}"] = box(a, bh2, t, x - a / 2, y - bh2 / 2, bottom)
        if "port" in c:
            side = c["port"]
            require(side in ("front", "back", "left", "right"), "unknown port side")
            require(
                bottom - gap > wall and bottom + t + gap < height,
                "port crosses floor or lid",
            )
            if side in ("front", "back"):
                cut = box(
                    a + 2 * gap,
                    wall + 2,
                    t + 2 * gap,
                    x - a / 2 - gap,
                    -1 if side == "front" else h - wall - 1,
                    bottom - gap,
                )
            else:
                cut = box(
                    wall + 2,
                    bh2 + 2 * gap,
                    t + 2 * gap,
                    -1 if side == "left" else w - wall - 1,
                    y - bh2 / 2 - gap,
                    bottom - gap,
                )
            require(
                math.isclose(
                    cut.intersect(tray).Volume(),
                    wall
                    * (t + 2 * gap)
                    * ((a if side in ("front", "back") else bh2) + 2 * gap),
                    abs_tol=1e-5,
                ),
                "opening intersects a post, edge or other cutout",
            )
            tray = tray.cut(cut)
    for i, m in enumerate(p.get("modules", [])):
        fields(m, "part at size")
        x, y = dims(m["at"], 2)
        a, bh2, t = dims(m["size"], 3)
        bodies[f"module_{i}"] = box(
            a, bh2, t, margin + x - a / 2, margin + y - bh2 / 2, z + bt
        )
    if remaining:
        notes.append(
            "Missing component envelopes: "
            + ", ".join(f["reference"] or f["footprint"] for f in remaining)
        )
    notes.append(
        "Check bolt lengths, hardware envelopes, connector reach and manufacturing tolerances."
    )
    return {"enclosure": tray.clean(), "lid": lid, "board": pcb, **bodies}


def preview(parts, path):
    # Orthographic projection and per-pixel depth for intersecting screen triangles.
    import numpy as np

    meshes = []
    palette = [[63, 139, 190], [35, 148, 120], [60, 70, 91], [216, 157, 70]]
    camera = np.array([[0.866, 0.5, 0.707], [0.866, -0.5, -0.707], [0, -1, 0.707]])
    for i, s in enumerate(parts.values()):
        vertices, triangles = s.tessellate(0.05, 0.12)
        xyz = np.array([v.toTuple() for v in vertices])
        indices = np.array(triangles)
        a, b, c = xyz[indices].transpose(1, 0, 2)
        normals = np.cross(b - a, c - a)
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-20)
        light = np.clip(0.74 + normals @ [-0.26, 0.14, 0.44], 0.38, 1.18)
        colors = np.clip(light[:, None] * palette[i % 4], 0, 255)
        meshes.append((xyz @ camera, indices, colors))
    points = np.vstack([m[0] for m in meshes])
    lo, hi = points.min(0), points.max(0)
    scale = min(1580 / (hi[0] - lo[0]), 980 / (hi[1] - lo[1]))
    frame = np.full((1200, 1800, 3), [241, 245, 249], dtype=np.uint8)
    depth = np.full(frame.shape[:2], -np.inf)
    for coords, indices, colors in meshes:
        coords = (coords - (hi + lo) / 2) * scale + [900, 600, 0]
        for tri, color in zip(coords[indices], colors):
            (x, y, z), b, c = tri
            bx, by, bz = b - tri[0]
            cx, cy, cz = c - tri[0]
            det = bx * cy - cx * by
            if abs(det) < 1e-7:
                continue
            left, top, _ = np.ceil(tri.min(0)).astype(int)
            right, bottom, _ = np.floor(tri.max(0)).astype(int) + 1
            yy, xx = np.ogrid[top:bottom, left:right]
            u = ((xx - x) * cy - (yy - y) * cx) / det
            v = ((yy - y) * bx - (xx - x) * by) / det
            dz = z + u * bz + v * cz
            buf = depth[top:bottom, left:right]
            mask = (u >= -1e-8) & (v >= -1e-8) & (u + v <= 1.00000001) & (dz > buf)
            buf[mask] = dz[mask]
            frame[top:bottom, left:right][mask] = color
    Image.fromarray(frame).resize((900, 600), Image.Resampling.LANCZOS).save(path)


def annotate(parts, name, other, overlap, path, fraction):
    """Project the two solids and actual common volume onto the XY plane."""
    scene = cq.Compound.makeCompound([parts[name], parts[other]]).BoundingBox()
    scale = min(820 / scene.xlen, 440 / scene.ylen)
    image = Image.new("RGB", (900, 600), "#f1f5f9")
    draw = ImageDraw.Draw(image)

    def project(v):
        return (
            450 + (v.x - scene.center.x) * scale,
            325 - (v.y - scene.center.y) * scale,
        )

    def paint(shape, color):
        vertices, triangles = shape.tessellate(0.05, 0.15)
        pts = [project(v) for v in vertices]
        for tri in triangles:
            draw.polygon([pts[i] for i in tri], fill=color)

    paint(parts[other], "#8bb6cd")
    paint(parts[name], "#55a89b")
    paint(overlap, "#cf2941")
    draw.text(
        (30, 15), f"Interference   /   {name} + {other}", fill="#173348", font_size=24
    )
    draw.text(
        (30, 54),
        f"{overlap.Volume():.3f} cubic mm of overlap in red   |   XY projection   |   travel {fraction:.1%}",
        fill="#992434",
        font_size=17,
    )
    image.save(path)


def check_motion(parts, motion, out):
    moving = None
    samples = 1
    vector = [0, 0, 0]
    if motion is not None:
        fields(motion, "part delta samples")
        moving = motion["part"]
        samples = motion["samples"]
        require(
            moving in parts and type(samples) == int and 2 <= samples <= 100,
            "expected an assembly part and 2..100 samples",
        )
        vector = dims(motion["delta"], 3, -100000)
    for i in range(samples):
        fraction = i / max(1, samples - 1)
        state = parts.copy()
        if i:
            state[moving] = parts[moving].translate(tuple(fraction * d for d in vector))
        done = {}
        collisions = []
        for name, s in state.items():
            for other, obj in done.items():
                if i and moving not in (name, other):
                    continue
                common = s.intersect(obj)
                volume = common.Volume()
                if volume > 1e-6:
                    if not collisions:
                        annotate(
                            state, name, other, common, out / "collision.png", fraction
                        )
                    collisions.append({"parts": [name, other], "volume_mm3": volume})
            done[name] = s
        if collisions:
            return {
                "verdict": "fail",
                "collisions": collisions,
                "fraction": fraction,
                "sample": i,
                "annotation": "collision.png",
                "fix": "Inspect the highlighted overlap, adjust placement or travel and rebuild.",
                "basis": "First failing translation sample. Red shows the first pair. Between-sample interference and surface-only contact are unchecked.",
            }
    return None


def main(req):
    p = req["spec"]
    out = Path(req["out"])
    k = p["kind"]
    notes, bom = [], []
    if k == "enclosure":
        parts = enclosure(
            p, req["pcb"], req["clearance_diameter"], notes, bom, req["min_clearance"]
        )
    elif k == "assembly":
        fields(p, "kind parts motion")
        require(1 <= len(p["parts"]) <= 32, "expected 1..32 parts")
        parts = {}
        for item in p["parts"]:
            fields(item, "name file at")
            name = item["name"]
            path = Path(req["base"]) / item["file"]
            require(
                re.fullmatch("[a-z][a-z0-9_]{0,39}", name)
                and name not in parts
                and name != "assembly"
                and path.suffix.lower() in (".step", ".stp"),
                "invalid part name or STEP path",
            )
            shift = dims(item["at"], 3, -100000)
            imported = cq.importers.importStep(str(path)).vals()
            require(len(imported) == 1, "supply one solid per STEP file")
            parts[name] = imported[0].translate(tuple(shift))
    else:
        parts = {k: part(p, req["clearance_diameter"])}
    for name, s in parts.items():
        shape_ok(s, name)
    volumes = {name: s.Volume() for name, s in parts.items()}
    failed = check_motion(parts, p.get("motion"), out)
    if failed:
        print(json.dumps(failed))
        return
    if "motion" in p:
        notes.append(
            f"Tested {p['motion']['samples']} linear translation samples. Motion between samples and surface contact unchecked."
        )
    for name, s in parts.items():
        file = str(out / (name + ".step"))
        cq.exporters.export(s, file)
        loaded = cq.importers.importStep(file).val()
        shape_ok(loaded, name)
        require(
            math.isclose(loaded.Volume(), s.Volume(), rel_tol=1e-6),
            f"STEP volume changed for {name}",
        )
        require(
            s.exportStl(str(out / (name + ".stl")), 0.02, 0.15), "STL export failed"
        )
        bom.append((name, 1, ""))
    if len(parts) > 1:
        cq.exporters.export(
            cq.Compound.makeCompound(list(parts.values())), str(out / "assembly.step")
        )
    with (out / "bom.csv").open("w", newline="") as f:
        csv.writer(f).writerows([("item", "quantity", "grip_mm"), *bom])
    preview(
        {n: s for n, s in parts.items() if k != "enclosure" or n != "lid"},
        out / "preview.png",
    )
    print(
        json.dumps(
            {
                "verdict": "incomplete" if notes else "pass",
                "volume_mm3": volumes,
                "open": notes,
                "basis": "STEP solid validity and volume round trip, pairwise modeled solid interference above 1e-6 mm³. Excludes loads, fits, electrical checks, unmodeled hardware and process capability.",
            }
        )
    )


try:
    main(json.load(sys.stdin))
except Exception as e:
    sys.exit(f"{type(e).__name__}: {e}")
