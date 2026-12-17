---
name: cadproof
description: Generate a rectangular mounting plate with screw holes, inspect a STEP part, or check ISO fits and tolerances using the bundled Cadproof MCP server.
---

For a four-hole mounting plate, ask for missing dimensions and the screw size.
Use millimetres. Call cadproof_plate with width, height, thickness, screw,
a new absolute step_path and either inset or pitch [X,Y]. For a revision,
reuse the previous dimensions except where requested and save a new file.
Report the measured hole spacing, diameter, output path and unresolved checks.

Use cadproof_inspect for STEP geometry. For engineering checks, request
cadproof_schema first, then use cadproof_check. Distinguish incomplete
checks from passes. The bundle is version 0.2.1 and lacks device compilation.
