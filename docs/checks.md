# Engineering verification

[Cadproof](../README.md) · [Installation](install.md) · [Design guide](design.md) · [Verification](checks.md)

## Check a real part

From the repository root, inspect the [sample plate](../tests/plate.step) exported by build123d and check it against [its design requirements](../examples/plate.toml).

```sh
cadproof inspect tests/plate.step
cadproof check examples/plate.toml tests/plate.step
```

| Feature | Measured in STEP | Requirement | Result |
|---|---|---|---|
| Mounting holes | 4 × Ø6.6 mm | Four M6 clearance holes | Pass, within 6.4–7.0 mm |
| Axle bore | Ø10 mm | H7/g6 clearance fit | 5–29 µm calculated clearance |
| Locating boss | Ø20 mm | H7/g6 clearance fit | 7–41 µm calculated clearance |

The STEP file supplies nominal diameters. The tolerance classes come from TOML. Cadproof calculates the clearance range for mating parts manufactured to those limits.

Change the required screw count to five and the check fails. Remove the locating boss declaration and the verdict becomes `incomplete` because the export contains an unexplained feature.

## Check a bolt pattern

A plate can have four correctly sized holes and still miss every mounting screw. With a source build, run the [mounting pattern example](../examples/pattern.toml) against the [exported plate](../examples/backplate.step).

```sh
cadproof check examples/pattern.toml examples/backplate.step
```

Add both fields to a `[[hole]]` declaration to enable the separate `hole_position` check.

```toml
centers_xy = [[-40,-25],[40,-25],[-40,25],[40,25]]
position_tolerance_mm = 0.1
```

Use the mating part or drawing to set the targets and allowed radial error in the STEP coordinate system. This example assumes an origin at the plate center. The check requires a unique Z-parallel hole in the specified diameter range for each target. It rejects ambiguous matches and reused holes. Without these fields only counts and diameters are checked.

A shift of 0.08 mm in both X and Y gives a radial error of about 0.113 mm and fails this example. The chosen limit is a design requirement, independent of printer accuracy. [See the 14 test plates](../bench/checks/RESULTS.md#step-defect-detection).

## Use with Claude Code

With the server registered, try this prompt from the repository root.

> Use cadproof to check tests/plate.step against examples/plate.toml. Report the hole count, calculated clearances and anything you couldn't verify. Leave the files unchanged.

For a new design, ask Claude to export each part separately from build123d, CadQuery or another STEP writer. Have it check the export after each edit against the original requirements.

For board-derived geometry, inspect the board first and provide missing component sizes and orientations.

## What it checks

| Section | Check |
|---|---|
| `hole` | Screw clearance (ISO 273) and tap holes (ISO 965-1 6H), **read from STEP** |
| `fit` | ISO 286 limits and fits to 120 mm, nominal size **read from STEP** |
| `stack` | 1D tolerance stack with worst case, RSS, Monte Carlo, largest contributor |
| `bolt`, `shear` | Preload, torque, joint separation, bolt shear, plate bearing (ISO 898-1) |
| `beam`, `plate`, `column` | Bending, deflection, stress concentration at a hole, buckling |
| `shaft`, `bearing` | Goodman fatigue and yield, ISO 281 L10 life |
| `derate` | Electrical part stress against its rating |

Available MCP tools include `cadproof_diff`, `cadproof_design`, `cadproof_plate`, `cadproof_schema`, `cadproof_inspect`, `cadproof_check`. To run checks in CI, use `cadproof check project.toml part.step`.

## Limits

- The STEP reader handles one part per file and reads cylinders only. It does not check hole depth, arbitrary-axis position or edge distance.
- Strength checks use the numbers that the agent declares. They use closed-form calculations. They do not run FEA or compare loads with the model.
- It does not check GD&T or make drawings.
- Each result has a `basis` that names its method and what it leaves out.
- Reference values are re-typed, not copied from the paid standards. The ISO 286 values agree with two independent open data sets. Check the current standard before production.

**A pass is not a safety approval.** A qualified person must review any design that can hurt someone.
