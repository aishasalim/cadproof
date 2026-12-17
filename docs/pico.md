# Raspberry Pi Pico R3 enclosure

[![Exploded assembly rendered from the Pico R3 STEP and the generated case](pico.png)](../examples/pico.toml)

[Tray STL](../examples/pico/enclosure.stl) · [Lid STL](../examples/pico/lid.stl) · [Design](../examples/pico.toml) · [Revision benchmark](../bench/pico.py)

**Digital prototype.** The two STL files come from the initial design. They have not been printed or physically fitted. The board is the original Pico R3 without pin headers. Check your board variant before using the model.

## Build it

Run from a checkout on macOS or Linux with Rust and uv. The fetch script downloads [Raspberry Pi’s Pico R3 STEP](https://pip.raspberrypi.com/categories/610-raspberry-pi-pico) into `target/pico.step` and verifies its SHA-256. Cadproof itself runs locally. The manufacturer’s STEP is not bundled.

```sh
cargo build --release --locked
uv venv --python 3.12 target/hw
uv pip install --python target/hw/bin/python -r requirements-hardware.txt
export CADPROOF_PYTHON="$PWD/target/hw/bin/python"
export PATH="$PWD/target/release:$PATH"
"$CADPROOF_PYTHON" examples/fetch_pico.py
cadproof design examples/pico.toml pico-case
```

Exit **3** is expected. The modeled checks passed and physical checks remain open. Inspect `verification.json`, `preview.png`, `assembly.step`, the separate tray and lid files and `bom.csv`. STEP parts retain assembly coordinates. STL parts sit separately at Z = 0.

## Change one dimension at a time

```sh
printf 'headroom = 5.5\n' > lower.toml
cadproof revise pico-case lower.toml lower-case
cadproof diff pico-case lower-case
printf 'opening_width = 8\n' > narrow.toml
cadproof revise lower-case narrow.toml blocked
```

The first revision retains the board and lowers the lid by 0.5 mm. The second exits **1** because the test plug overlaps the tray. A failed fit leaves a report and no STEP or STL outputs. Volume collisions also generate a PNG. Start the next revision from the last working directory. Exit **2** means invalid input or a build error.

![Red marks the obstruction when the opening is too narrow](pico-collision.png)

With the [full Claude Code plugin](install.md#claude-code-plugin) and the new source binary, try this prompt after fetching the board.

> Build examples/pico.toml using cadproof_design. Then lower the lid by 0.5 mm using base_dir and a new output directory. Keep the mounting pattern, plug, and print requirements. Report the clearance before and after and tell me what still needs a physical test.

In one live three-turn Haiku session with the full MCP server, the agent built the original, lowered the lid and tried the narrower notch. The reports showed 3.27 mm and 2.77 mm of lid clearance, then 24 mm³ of plug interference. This run started from the template and used explicit instructions to call Cadproof.

## What stays fixed

The `step_case` template assumes the largest solid by volume is the PCB, with vertical round through holes and a single rear connector. The tray follows the rectangular board bounds. After rotation around X, the underside at the lower left becomes the origin. The positive Y side faces the connector. For a different board, start a new design from `cadproof schema step_case` and supply its file, digest, orientation and measured requirements. The Pico dimensions are specific to that board.

The revision command rejects changes to the source path or `[requirements]`. Replacing the source file also fails its digest check. These constraints apply through the revision command. Saved TOML files remain editable.

| Check | Initial design |
|---|---|
| Board | 17 imported solids, 21 × 51 × 1 mm PCB |
| Mounts | Four Ø2.1 mm PCB bores, 11.4 × 47 mm pitch, Ø2.3 mm post bores |
| Closed lid | 3.27 mm nominal gap above the highest component, 0.5 mm required |
| Rear access | 10 × 6 mm rectangular plug path, 2.30 mm recess, 3 mm allowed |
| Print assumptions | 2 mm walls and lid, 1.2 mm minimum for the selected sections |

The opening is a top-open notch. Its height parameter places the sill half that distance below the connector center. The plug test sweeps a rectangular volume outward from the declared face. It cannot verify actual plug engagement. The checker reopens tray and lid STEP files, checks bore positions, seat height and modeled interference above 0.000001 mm³. The volume threshold filters numerical noise. It describes no manufacturing precision.

## Reproduce the test

```sh
"$CADPROOF_PYTHON" bench/pico.py --out target/pico-run
```

The [results CSV](../bench/pico-results.csv) lists the measured gaps, recesses and failures per build. The [script](../bench/pico.py) runs 15 successive edits to the same design. It checks saved settings, the original mounting pattern, lid height and paired mesh edges. Seven deliberately invalid changes branch from the final accepted revision. They cover thin walls, insufficient headroom, excessive plug recess, three blocked plug paths and a connector collision. Two additional attempts change the protected board path or wall requirement. CI uses a synthetic board for one revision and the failure tests without downloading vendor files. These are scripted tests, independent of model behavior.

## Physical fit checklist

1. Measure your board and plug, including the molded plug body. Update the initial requirements for your hardware.
2. Inspect the two STL files in your slicer at millimeter scale. Check wall paths, post bores, hole compensation and the remaining material around the USB notch.
3. Test the tray with the board unpowered. Verify the posts line up without flexing the PCB. Inspect screw head, nut and component clearances. The BOM lists grip dimensions only. Choose bolt lengths for the actual hardware.
4. Try the cable and lid together. Check button and pin access, ventilation, and the actual assembly sequence. The sample has no separate button or GPIO openings. Record the printer, material, settings and measured gaps before making any fit claim.
