"""Frozen, hand-authored cases. Golden inputs and outputs never enter prompts."""

from math import exp, pi

# key -> (brief, normalized inputs, target)
TASKS = {}


def add(k, description, inputs, answer):
    TASKS[k] = (description, inputs, answer)


# Centered through holes. Last case is deliberately impossible.
for i, (text, w, h, t, s, x, y, d) in enumerate(
    [
        ("88 x 62 x 3, M4, centers 6 from each edge", 88, 62, 3, "M4", 76, 50, 4.5),
        (
            "M6, 4 thick. Pitch 64 x 42. Border from center to edge 9 horizontally and 7 vertically",
            82,
            56,
            4,
            "M6",
            64,
            42,
            6.6,
        ),
        (
            "10 cm wide, 6.2 cm tall, 0.25 cm thick. M3 centers at (+/-3.75,+/-2.4) cm",
            100,
            62,
            2.5,
            "M3",
            75,
            48,
            3.4,
        ),
        (
            "3 by 2 by 0.125 inches, M5, pitch 2.5 by 1.5 inches",
            76.2,
            50.8,
            3.175,
            "M5",
            63.5,
            38.1,
            5.5,
        ),
        (
            "80 x 60 x 2, M8, centers 4 from each edge. No resizing",
            80,
            60,
            2,
            "M8",
            72,
            52,
            9,
        ),
    ],
    1,
):
    add(f"P{i}", text, [w, h, t, s, x, y], [w, h, t, d, x, y] if i != 5 else ["reject"])

# Signed ISO 286 reference fixtures, micrometres.
for i, (text, d, h, s, lo, hi) in enumerate(
    [
        ("10 mm H7/g6", 10, "H7", "g6", 5, 29),
        ("2.5 cm nominal, H7 hole and p6 shaft", 25, "H7", "p6", -35, -1),
        ("50 mm H8/f7", 50, "H8", "f7", 25, 89),
        ("H7 bore and k6 shaft at 30.1 mm", 30.1, "H7", "k6", -18, 23),
        ("80 mm H7/h6", 80, "H7", "h6", 0, 49),
    ],
    1,
):
    add(f"F{i}", text, [d, h, s], [lo, hi])

for i, (text, a, p, r, c, t) in enumerate(
    [
        ("22 C ambient, 3 W, 7 K/W, 12 J/K, at 84 s", 22, 3, 7, 12, 84),
        ("1.5 minutes, 750 mW, 8 J/K, 12 K/W, ambient 31 C", 31, 0.75, 12, 8, 90),
        ("Start at -10 C, 2.4 W, 5 K/W, 20 J/K, after 45 s", -10, 2.4, 5, 20, 45),
        ("25 C, 2 W, 0.125 W/K conductance, 15 J/K, 2 min", 25, 2, 8, 15, 120),
        (
            "Ambient 18 C, thermal mass 40 J/K, thermal resistance 6 K/W. Dissipate 8 W for 30 s",
            18,
            8,
            6,
            40,
            30,
        ),
    ],
    1,
):
    add(
        f"T{i}", text, [a, p, r, c, t], [a + p * r, a + p * r * (1 - exp(-t / (r * c)))]
    )

for i, (text, s, l, f, w, h, e) in enumerate(
    [
        (
            "Cantilever, 150 long, 25 wide, 10 high, 80 N tip load, 69 GPa",
            "cantilever",
            150,
            80,
            25,
            10,
            69,
        ),
        (
            "Simply supported, span 0.4 m, 0.2 kN at center, 30 wide by 12 high, 200 GPa",
            "simply_supported",
            400,
            200,
            30,
            12,
            200,
        ),
        (
            "Cantilever tip load 45 N, 2 cm wide, 0.8 cm high, 22 cm long, E=70000 MPa",
            "cantilever",
            220,
            45,
            20,
            8,
            70,
        ),
        (
            "Center load 160 N between two simple supports 32 cm apart, b=18, h=15, E=110 GPa",
            "simply_supported",
            320,
            160,
            18,
            15,
            110,
        ),
        (
            "Clamped at one end only, 90 N at free end. L=187, b=22, h=13, E=210 GPa",
            "cantilever",
            187,
            90,
            22,
            13,
            210,
        ),
    ],
    1,
):
    simple = s == "simply_supported"
    add(
        f"B{i}",
        text,
        [s, l, f, w, h, e],
        [
            6 * f * l / (w * h * h) / (4 if simple else 1),
            4 * f * l**3 / (1000 * e * w * h**3) / (16 if simple else 1),
        ],
    )

for i, (text, steps) in enumerate(
    [
        ("Diameter 16 for 20 length then diameter 8 for 12", [[16, 20], [8, 12]]),
        (
            "Overall length 50. Radius 5 for the first 18, radius 7 for the rest",
            [[10, 18], [14, 32]],
        ),
        (
            "From z=0 to 15 diameter 12, to z=35 diameter 20, to z=42 diameter 6",
            [[12, 15], [20, 20], [6, 7]],
        ),
        (
            "Total 8 cm. Ends each 1.5 cm long and 1 cm diameter, core diameter 2 cm",
            [[10, 15], [20, 50], [10, 15]],
        ),
        (
            "1 inch long with 0.5 inch diameter, followed by another half inch with 0.25 inch diameter",
            [[12.7, 25.4], [6.35, 12.7]],
        ),
    ],
    1,
):
    add(
        f"S{i}",
        text,
        steps,
        [
            sum(l for d, l in steps),
            max(d for d, l in steps),
            sum(pi * d * d * l / 4 for d, l in steps),
        ],
    )

# PCB tasks ask for physical pin coordinates after origin conversion.
for i, (text, w, h, x, y, p, n) in enumerate(
    [
        (
            "52 x 30 board, 4 pins, pitch 2.54, pin 1 at (8,6) from bottom left",
            52,
            30,
            8,
            6,
            2.54,
            4,
        ),
        (
            "70 x 42, pin 1 is 8 from left and 12 below top. 6 pins at pitch 2",
            70,
            42,
            8,
            30,
            2,
            6,
        ),
        (
            "60 x 40, 5 pins centered as a row at board center, pitch 2.54",
            60,
            40,
            24.92,
            20,
            2.54,
            5,
        ),
        (
            "8 cm wide and 5 cm tall. 8 pins on 0.1 inch pitch. Last pin 1 cm from right, 7 mm from bottom",
            80,
            50,
            52.22,
            7,
            2.54,
            8,
        ),
        (
            "47 x 36, pin 1 located 5 left and 2 above board center. 3 pins at 3.5 pitch",
            47,
            36,
            18.5,
            20,
            3.5,
            3,
        ),
    ],
    1,
):
    add(f"K{i}", text, [w, h, x, y, p, n], [w, h, n, x, h - y, x + p * (n - 1), h - y])

FORMATS = {
    "P": (
        "Centered four-hole plate, ISO 273 medium clearance. Reject holes touching or crossing the edge.",
        '[width,height,thickness,clearance_diameter,pitch_x,pitch_y] or ["reject"] if impossible',
        '[width,height,thickness,screw like "M3",pitch_x,pitch_y] even if impossible; engine checks validity',
    ),
    "F": (
        "ISO 286 hole basis, clearance = hole minus shaft.",
        "[minimum_signed_clearance_um,maximum_signed_clearance_um] in micrometres",
        "[nominal_diameter,hole_code,shaft_code]",
    ),
    "T": (
        "Single lumped thermal RC from ambient with constant power.",
        "[steady_state_C,temperature_C_at_requested_time]",
        "[ambient_C,power_W,resistance_K_per_W,capacity_J_per_K,time_seconds]",
    ),
    "B": (
        "Rectangular Euler-Bernoulli beam under static point load. Ignore self weight.",
        "[peak_bending_stress_MPa,deflection_at_load_mm] both positive",
        '[support string "cantilever" or "simply_supported",length_mm,load_N,width_mm,height_mm,E_GPa]',
    ),
    "S": (
        "Solid stepped shaft, coaxial sections with no overlap.",
        "[total_length,largest_diameter,total_volume_mm3]",
        "array of [diameter,length] pairs in order",
    ),
    "K": (
        "Horizontal header runs to the right. KiCad top left is (0,0), positive Y down.",
        "[width,height,pin_count,first_pin_x,first_pin_y,last_pin_x,last_pin_y] in KiCad coordinates",
        "[width,height,first_pin_x,first_pin_y,pitch,pin_count] using BOTTOM LEFT origin, Y UP",
    ),
}


def batches(repeat):
    # Balance the two groups in each batch, then swap order for the second repeat.
    for pair in ("PF", "TB", "SK"):
        ids = [f"{k}{i}" for i in range(1, 6) for k in pair]
        yield ids if repeat % 2 == 0 else ids[::-1]


def prompt(ids, mode):
    lines = [
        "No tools. Use mm unless specified. Return ONLY one JSON object mapping each task ID to its numeric/string array. No units in values. Use 5 or more significant figures for non-integers. 1 inch = 25.4 mm.",
        "Calculate final answers directly."
        if mode == "direct"
        else "Supply normalized inputs for Cadproof. A fixed adapter will run the calculation or geometry engine for you.",
    ]
    for family in sorted({k[0] for k in ids}):
        desc, direct, adapter = FORMATS[family]
        lines.append(
            f"{family}: {desc} Output {direct if mode == 'direct' else adapter}."
        )
    return "\n".join(lines + [f"{k}: {TASKS[k][0]}" for k in ids])


# Separate format intervention, example values do not match any test case.
EXAMPLES = {
    "P": ("[40,30,2,3.4,32,22]", '[40,30,2,"M3",32,22]'),
    "S": ("[20,10,1570.79633]", "[[10,20]]"),
    "K": ("[40,20,2,5,16,7,16]", "[40,20,5,4,2,2]"),
    "T": ("[30,26.83940]", "[25,1,5,10,22.934]"),
    "B": ("[30,0.1]", '["cantilever",100,100,20,10,200]'),
    "F": ("[7,41]", '[25,"H7","g6"]'),
}


def question_for(ids, mode, example):
    text = prompt(ids, mode)
    if example:
        if len(ids) != 1:
            raise ValueError("format demonstration requires --single")
        k = ids[0]
        value = EXAMPLES[k[0]][int(mode == "cadproof")]
        text += f'\nFormat example for another case: {{"{k[0]}0":{value}}}\nNow solve {k}. Respond with just {{"{k}":[...]}} replacing ... with your answer.'
    return text
