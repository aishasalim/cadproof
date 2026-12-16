---
name: cadproof
description: Use when you create or change a CAD model or STEP file, or choose a hole size, fit, tolerance, bolt, shaft, bearing, beam or part rating. Checks the real geometry and the numbers against engineering standards.
---

# cadproof

If the `cadproof_check` tool is missing, the binary is not installed. Ask the user before you run:

    curl -fsSL https://raw.githubusercontent.com/aishasalim/cadproof/main/install.sh | sh

Loop:

1. Call `cadproof_schema` once.
2. Write the model as code (build123d or CadQuery). Export each part as its own STEP file.
3. Call `cadproof_check` with the project text and the absolute `step_path`.
4. On `fail`, apply the fix to the model, export, and check again. Do not weaken a requirement to get a pass.
5. On `incomplete`, declare each item in `open`, or tell the user why it stays open.

Ask the user for loads and safety factors. Do not invent them.
Report the verdict together with what each `basis` does not include. A pass is not a safety approval.
