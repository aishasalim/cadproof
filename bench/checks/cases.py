"""Same tasks and requested precision for both conditions."""

import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLI = HERE.parents[1] / "target/release/cadproof"
MODELS = ("haiku", "sonnet", "opus")
FIELDS = {
    "fit": ["min_clearance_um", "max_clearance_um"],
    "beam": ["stress_mpa", "deflection_mm"],
    "bearing": ["l10_hours"],
    "thermal": ["steady_c", "transient_c"],
}
CASES = {}


def add(key, kind, spec, passed, *numbers):
    body = f'[[{kind}]]\nname="{key}"\n' + "".join(
        f"{k}={json.dumps(v)}\n" for k, v in spec.items()
    )
    CASES[key] = (kind, body, [passed, *numbers])


for i, (d, h, s, lo, hi) in enumerate(
    [(25, "H7", "p6", -35, -1), (50, "H8", "f7", 25, 89), (30.1, "H7", "k6", -18, 23)],
    1,
):
    add(
        f"F{i}",
        "fit",
        {"diameter": d, "hole": h, "shaft": s, "want": "clearance"},
        lo >= 0,
        lo,
        hi,
    )
for i, (support, l, f, w, h, e, limit) in enumerate(
    [
        ("cantilever", 137, 177, 21, 12, 69, 0.71),
        ("simply_supported", 391, 426, 19, 14, 203, 0.65),
        ("cantilever", 197, 121, 17, 9, 207, 1.7),
    ],
    1,
):
    free = support == "cantilever"
    stress = 6 * f * l / (w * h * h) / (1 if free else 4)
    delta = 4 * f * l**3 / (1000 * e * w * h**3) / (1 if free else 16)
    add(
        f"B{i}",
        "beam",
        {
            "support": support,
            "length": l,
            "load_n": f,
            "width": w,
            "height": h,
            "e_gpa": e,
            "yield_mpa": 250,
            "safety_factor": 2,
            "max_deflection": limit,
        },
        stress <= 125 and delta <= limit,
        stress,
        delta,
    )
for i, (kind, c, p, rpm, minimum) in enumerate(
    [
        ("ball", 5170, 731, 1550, 4000),
        ("roller", 7860, 1317, 1780, 3500),
        ("roller", 9210, 1130, 2910, 6100),
    ],
    1,
):
    hours = 1e6 * (c / p) ** (3 if kind == "ball" else 10 / 3) / (60 * rpm)
    add(
        f"L{i}",
        "bearing",
        {"kind": kind, "rating_n": c, "load_n": p, "rpm": rpm, "min_hours": minimum},
        hours >= minimum,
        hours,
    )
for i, (a, p, r, c, t, limit) in enumerate(
    [
        (24, 4.7, 11.3, 7.2, 57, 76),
        (31, 2.6, 14.8, 3.7, 102, 70),
        (19, 8.3, 6.9, 11.6, 39, 80),
    ],
    1,
):
    add(
        f"T{i}",
        "thermal",
        {
            "ambient_c": a,
            "power_w": p,
            "resistance_k_w": r,
            "capacity_j_k": c,
            "seconds": t,
            "max_c": limit,
        },
        a + p * r <= limit,
        a + p * r,
        a + p * r * (1 - math.exp(-t / (r * c))),
    )


def project(trial):
    return '[project]\nname="audit"\n' + "".join(
        CASES[k][1] for k in list(CASES)[:: 1 if trial == 0 else -1]
    )


def prompt(trial, enabled):
    method = (
        "Use cadproof_check via MCP with the exact project below, no STEP path."
        if enabled
        else "Solve directly without tools."
    )
    return (
        method
        + """ Report individual check results, not the overall project verdict. Return ONLY a JSON object keyed by each case name, values arrays [pass_boolean,number,...] using at least 6 significant digits. ISO 286 fit numbers: signed minimum and maximum clearance in micrometers (negative means interference). Beam: stress MPa and deflection mm for tip-loaded cantilever or midspan-loaded simply supported, height along load; check both safety factor and deflection. Bearing: ISO 281 L10 hours. Thermal: steady and transient temperatures C, constant power starting at ambient with lumped RC, judge steady against max. Lengths mm. No changes to inputs.\n"""
        + project(trial)
    )


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()
