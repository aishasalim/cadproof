"""Draw the first Haiku Cadproof exports and the full token comparison."""

import json
import re
from xml.etree import ElementTree as ET

import cadquery as cq
from verify import FORMATS, HERE, MODELS, build, decode, replay


def drawing(s, x, plate):
    svg = cq.exporters.getSVG(
        s,
        {
            "showHidden": False,
            "projectionDir": (1, -1.6, 2.7) if plate else (1, -1.6, 1.2),
        },
    )
    paths = [
        p.attrib["d"]
        for p in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}path")
    ]
    coords = [
        float(a)
        for p in paths
        for a in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[Ee][-+]?\d+)?", p)
    ]
    xs, ys = coords[::2], coords[1::2]
    w, h = (104, 151) if plate else (151, 104)
    scale = min(w / (max(xs) - min(xs)), h / (max(ys) - min(ys)))
    return (
        f'<g transform="translate({x},143) rotate({90 if plate else 0}) scale({scale},-{scale}) translate({-(min(xs) + max(xs)) / 2},{-(min(ys) + max(ys)) / 2})" stroke="#91e7df" stroke-width="{1.35 / scale}" fill="none">'
        + "".join(f'<path d="{p}"/>' for p in paths)
        + "</g>"
    )


def main():
    results = replay()
    r = next(
        r
        for r in map(json.loads, (HERE / "runs.jsonl").read_text().splitlines())
        if (r["alias"], r["arm"], r["trial"]) == ("haiku", "Cadproof", 0)
    )
    elements = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1140 558" width="1140" height="558" font-family="Arial, sans-serif"><rect width="1140" height="558" fill="#101e2d" rx="18"/>'
    ]

    def label(x, y, text, size=18, color="#eff6ff", anchor="start"):
        elements.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}">{text}</text>'
        )

    label(32, 48, "Six STEP exports from Haiku", 29)
    label(1106, 46, "CADPROOF   /   FIRST ATTEMPT", 16, "#91e7df", "end")
    for i, obj in enumerate(decode(r["reply"])):
        _, s = build(i, "Cadproof", json.dumps(obj, sort_keys=True))
        x = 105 + 186 * i
        elements.append(drawing(s, x, i < 3))
        label(
            x,
            227,
            [
                "Adapter",
                "Wider adapter",
                "Inch plate",
                "Stepped shaft",
                "Collared shaft",
                "Inch shaft",
            ][i],
            17,
            "#b4c8d8",
            "middle",
        )
    label(32, 293, "Output tokens across three runs", 26)
    colors = ["#aab8ff", "#5de0bf"]
    for i, a in enumerate(FORMATS):
        label(771 + 177 * i, 293, "■  " + a, 19, colors[i])
    totals = {
        (m, a): sum(results[m, a, t][1] for t in range(3))
        for m in MODELS
        for a in FORMATS
    }
    for j, m in enumerate(MODELS):
        y = 320 + j * 76
        label(32, y + 30, m.title(), 21)
        for i, a in enumerate(FORMATS):
            n = totals[m, a]
            w = 725 * n / max(totals.values())
            elements.append(
                f'<rect x="160" y="{y + i * 25}" width="{w}" height="17" rx="4" fill="{colors[i]}"/>'
            )
            label(172 + w, y + 15 + i * 25, f"{n:,}", 17)
        base, tool = [totals[m, a] for a in FORMATS]
        label(
            1104,
            y + 29,
            f"{1 - tool / base:.0%} fewer"
            if tool < base
            else f"{tool / base - 1:.0%} more",
            20,
            "#eff6ff",
            "end",
        )
    (HERE / "comparison.svg").write_text("\n".join(elements) + "\n</svg>\n")


if __name__ == "__main__":
    main()
