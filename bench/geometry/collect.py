"""Opt-in live calls. Never execute generated code."""

import argparse
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

BRIEFS = [
    "Adapter plate 90 x 60 x 3, four M3 holes inset 5 on every edge.",
    "Widen the original 90 x 60 x 3 adapter to 110, thicken to 4, keep the M3 bolt pattern inset 5 on the ORIGINAL plate. Preserve its spacing and center it.",
    "Plate 4 x 2.5 inches, 1/8 inch thick. Four M5 holes inset 3/8 inch on X and 1/4 inch on Y.",
    "Shaft from bottom up: 12 diameter for 8, then 8 diameter for 24.",
    "Shaft 60 long, 10 diameter except for a centered 18 diameter collar 6 thick and the final 8 of length turned down to 6 diameter.",
    "Shaft length 2.5 inches. First 1/2 inch has 3/4 inch diameter, next 1.25 inches has 1/2 inch diameter, rest 3/8 inch diameter.",
]
FORMATS = {
    "CadQuery": """Use CadQuery. Each answer is a JSON string containing one Python expression starting with cq.Workplane('XY'). For plates chain .box(width,height,thickness).faces('>Z').workplane().pushPoints([(x,y),...]).hole(diameter). For shafts start with .circle(radius).extrude(length), then chain .faces('>Z').workplane().circle(radius).extrude(length) per additional step. Use only these positional calls with literal numeric values, no arithmetic, imports or assignments.""",
    "Cadproof": """Use Cadproof. Each plate answer is a JSON object with width, height, thickness, screw (e.g. "M4") and either inset (one number) or pitch [X spacing,Y spacing]. Each shaft answer is a JSON object with kind "shaft" and steps [[diameter,length],...] from bottom to top. Use literal numeric values.""",
}


def prompt(arm):
    return (
        "Produce six STEP designs. No tools. Return only a JSON array of six answers in order. Output millimeters, 1 inch = 25.4 mm. Plates centered XY with a centered rectangle of four through holes, ISO 273 medium clearance (M3 3.4, M5 5.5). Shafts centered on Z starting at z=0.\n"
        + FORMATS[arm]
        + "\n"
        + "\n".join(BRIEFS)
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    opt = ap.parse_args()
    done = (
        {
            (r["alias"], r["arm"], r["trial"])
            for r in map(json.loads, opt.out.read_text().splitlines())
        }
        if opt.out.exists()
        else set()
    )
    for i in range(3):
        for j, alias in enumerate(["haiku", "sonnet", "opus"]):
            for arm in list(FORMATS)[:: (-1 if (i + j) % 2 else 1)]:
                if (alias, arm, i) in done:
                    continue
                question = prompt(arm)
                start = time.monotonic()
                with tempfile.TemporaryDirectory() as tmp:
                    data = json.loads(
                        subprocess.check_output(
                            [
                                "claude",
                                "-p",
                                question,
                                "--model",
                                alias,
                                "--tools",
                                "",
                                "--strict-mcp-config",
                                "--no-session-persistence",
                                "--output-format",
                                "json",
                            ],
                            cwd=tmp,
                            timeout=180,
                            text=True,
                        )
                    )
                if data.get("is_error"):
                    raise RuntimeError(data["result"])
                r = {
                    "alias": alias,
                    "model": ",".join(data["modelUsage"]),
                    "arm": arm,
                    "trial": i,
                    "prompt_sha256": hashlib.sha256(question.encode()).hexdigest(),
                    "seconds": round(time.monotonic() - start, 2),
                    "output_tokens": data["usage"]["output_tokens"],
                    "reply": data["result"],
                }
                print(alias, i, arm, r["seconds"], flush=True)
                with opt.out.open("a") as f:
                    print(json.dumps(r), file=f, flush=True)


if __name__ == "__main__":
    main()
