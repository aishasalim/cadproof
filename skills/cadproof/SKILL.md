---
name: cadproof
description: Use to generate KiCad layouts, PCB enclosures, gears, brackets, shafts, assemblies, PCB backplates and mounting plates or when generating, editing or reviewing CAD with build123d, CadQuery or FreeCAD, inspecting STEP files, sizing mounting holes for PCB enclosures, selecting ISO fits or checking tolerance stacks, fasteners, strength, bearings and electrical derating.
---

# cadproof

Use the MCP tools when available. If they are missing, try the CLI on PATH or in ~/.local/bin. If neither is available, follow the repository installation instructions.

For a rectangular plate with four centered clearance holes, call `cadproof_plate` directly. Provide width, height, thickness, screw (e.g. M3), a new .step output path in step_path and either pitch [X,Y] or inset. All lengths are mm. Ask for missing design dimensions. The tool generates and verifies the holes. Return the path and scope. CLI equivalent: `cadproof plate spec.toml output.step` with the same fields except step_path.

For a STEP board enclosure with a rear connector, request `cadproof_schema` with format=step_case. Use the actual source file and SHA-256, board orientation, mounting bore diameter/count and measured plug and process limits. Never assume the Pico template dimensions apply to another board. Use cadproof_design with absolute paths, then base_dir and a minimal patch for revisions. Preserve requirements and the last good build. Report failed checks, any collision image, and physical checks still open.

For a device with a two-layer header PCB and enclosure, request `cadproof_schema` with format=device. Translate the brief into TOML and call `cadproof_design`. Omit example analysis and cost sections unless the user supplies inputs. Use `base_dir` with a TOML patch to revise a saved build. Preserve previous outputs. Use `cadproof_diff` for changes, and include annotation paths when a dimension or collision fails. Never relax a hard limit. Require KiCad zone refill and DRC before making fabrication claims.

For KiCad, use `cadproof_inspect` with board_path. Read `cadproof_schema` with format=design for hardware generation, then call `cadproof_design` with design_toml and a new output_dir. Use absolute paths. Ask for missing envelope sizes, connector sides and loads. Use fix=true only for intended ISO medium clearances. Report open items even when files are produced. CLI equivalent: `cadproof design spec.toml new-dir`.

For engineering verification:

1. Read `cadproof_schema` or run `cadproof schema`. Start the TOML with `[project]` and a `name`.
2. Use the supplied STEP part or export each edited part separately. Call `cadproof_inspect` with an absolute `step_path` or run `cadproof inspect part.step`.
3. Write requirements from the design brief. Keep screw sizes, counts and fit requirements independent of the measured geometry. For Z-parallel mounting holes, if the schema supports `centers_xy` and `position_tolerance_mm`, use target coordinates and radial limits from the drawing or mating part. Preserve those targets across edits unless the mounting pattern changes. Report position as unchecked if requirements are missing. Ask for missing loads and safety factors.
4. Call `cadproof_check` with `project_toml` and `step_path` or run `cadproof check project.toml part.step`. For calculations alone, omit the STEP path and disclose that geometry was unchecked.
5. On failure, correct the source model if editing is in scope, re-export and rerun. Preserve the requirements. On incomplete results, resolve each open feature against the brief or report it as unresolved.

Report the verdict, measured dimensions, calculated limits and relevant exclusions from `basis`. A pass is not safety approval. Limit geometry claims to modeled features. Use KiCad for PCB design rules and connectivity.
