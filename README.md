# cadproof

**A Rust CLI and MCP server for parametric CAD, KiCad board layouts and STEP verification.** Generate parts from TOML, inspect exported holes and shafts, and check ISO fits and tolerances.

The 1.7 MB Apple Silicon binary includes the STEP reader, mounting plate generator, KiCad reader and writer, and engineering calculations. Complex solids and assemblies use an optional local CadQuery environment.

![KiCad board, generated enclosure, assembly check and lid export](examples/walkthrough.gif)

[Still image](examples/enclosure.png) · [KiCad input](examples/controller.kicad_pcb) · [Design parameters](examples/case.toml)

## Try it in Claude Code

With Node.js and Claude Code 2.1.275 or newer, run this once in Claude Code and approve the plugin when prompted.

```text
/plugin install cadproof-lite --marketplace aishasalim/cadproof
```

Restart Claude Code in a trusted project and ask “Make a 90 × 60 × 3 mm mounting plate with four M3 holes inset 5 mm. Save it as STEP and check the spacing.” Expect an 80 × 50 mm hole pattern. Lite downloads the v0.2.1 MCP bundle automatically. For device compilation, use the [full plugin](#claude-code-plugin) with a source build instead.

## Benchmarks

Three Claude models generated the same three plates and three stepped shafts using CadQuery expressions or Cadproof parameters. **All 108 attempts passed** the STEP geometry check. Cadproof used **31–43% fewer output tokens** over three runs.

![Six actual Haiku STEP exports and token usage by model](bench/geometry/comparison.svg)

| Claude 5.5 | CadQuery Pass@1 / @3 | Cadproof Pass@1 / @3 | CadQuery tokens | Cadproof tokens | Reduction |
|---|---:|---:|---:|---:|---:|
| Haiku | 6/6 · 6/6 | 6/6 · 6/6 | 8,780 | 4,985 | 43% |
| Sonnet | 6/6 · 6/6 | 6/6 · 6/6 | 2,523 | 1,697 | 33% |
| Opus | 6/6 · 6/6 | 6/6 · 6/6 | 2,177 | 1,502 | 31% |

Pass@1 counts first tries. Pass@3 counts designs that passed at least once in three independent runs. Each STEP file had to contain one valid solid with at least 99.9999% volume overlap (IoU) against a reference. Cadproof uses CadQuery for shafts. These figures measure output tokens on two supported part families and exclude input costs and runtime.

[Method and prompts](bench/geometry/README.md) · [Scores and mean IoU](bench/geometry/RESULTS.md) · [Raw responses](bench/geometry/runs.jsonl) · [PCB routing and enclosure revisions](bench/paired/README.md)

## Compile a device

Ask your agent to start from `cadproof_schema` with `format="device"`. The model translates the brief into TOML. Cadproof routes the PCB, generates mechanical parts and reports unresolved checks. Try the [four-wire adapter](examples/device.toml) with a source build and the [hardware environment](#generate-an-enclosure-from-kicad).

```sh
cadproof compile examples/device.toml adapter
cadproof revise adapter examples/revise.toml too-low
cadproof revise adapter examples/revise.toml repaired --fix
cadproof diff adapter repaired
```

The first build produces a 68 × 46 mm board, four mounting holes and an enclosure. Look in `electronics/` for the KiCad layout and routing overlay, and `mechanical/` for STEP, STL and PNG files. The top level contains the design history, BOM, assembly instructions and verification report.

![Generated two-layer adapter routing with keepout](examples/routing.svg)

Exit 3 means the files were generated with open checks. The second command intentionally fails with exit 1 because the requested 6 mm headroom leaves too little room. The repaired copy uses 9.6 mm. The original stays unchanged. Errors such as invalid input return 2.

[Compiler reference](COMPILER.md) · [Dimension feedback](examples/dimensions.svg) · [Motion interference](examples/collision.png) · [Revision tests and model comparison](bench/paired/README.md)

## Install Cadproof

[Download the MCP bundle](https://github.com/aishasalim/cadproof/releases/latest/download/cadproof.mcpb) for clients that support MCPB, or [get a native binary](https://github.com/aishasalim/cadproof/releases/latest) for the CLI and Claude Code. The [MCP Registry entry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.aishasalim%2Fcadproof/versions/latest) lists the current bundle and checksum.

The bundle includes macOS and Linux binaries for ARM64 and x86-64, and Windows x86-64. A Node launcher selects the local executable. For advanced geometry, set `CADPROOF_PYTHON` to a Python interpreter with the [hardware dependencies](requirements-hardware.txt).

### Claude Code plugin

For the compiler on this branch, run `cargo install --locked --path .` from a checkout and configure the hardware environment. For released features, use the published CLI.

Make sure `cadproof` is on Claude Code’s PATH, then run the following in Claude Code.

```text
/plugin install cadproof --marketplace aishasalim/cadproof
/reload-plugins
```

Try asking Claude to make a 90 × 60 × 3 mm mounting plate with four M3 holes inset 5 mm. For enclosures, configure the optional Python environment below before starting Claude Code.

## Generate an enclosure from KiCad

Run this example in a checkout with Rust and uv available.

```sh
cargo build --release --locked
export PATH="$PWD/target/release:$PATH"
uv venv --python 3.12 target/hw
uv pip install --python target/hw/bin/python -r requirements-hardware.txt
export CADPROOF_PYTHON="$PWD/target/hw/bin/python"
cadproof inspect examples/controller.kicad_pcb
cadproof design examples/case.toml case-output
```

The [example design](examples/case.toml) reads the board outline, drill pattern and J1 location from [KiCad](examples/controller.kicad_pcb). It supplies the connector envelope and selects the front wall for the opening. The output includes STEP and STL parts, an assembly STEP, PNG preview, BOM, editable TOML and JSON report. The example exits with **3** because bolt lengths, hardware envelopes, connector reach and manufacturing tolerances remain open.

If you prefer direct MCP registration, skip the plugin and register the source build once from the checkout.

```sh
claude mcp add --scope local --env CADPROOF_PYTHON="$CADPROOF_PYTHON" cadproof-dev -- "$PWD/target/release/cadproof" mcp
```

> Use cadproof to make a screwed enclosure for examples/controller.kicad_pcb. Use mm, wall 2, clearance 0.5, standoff 5, headroom 12, screws M3. J1 is 10 × 6 × 4 with a front opening. Save to a new directory and report unresolved checks.

## Design commands

Run `cadproof schema design` for the compact format. Use a new output directory for each run. CLI paths in TOML resolve relative to that file. MCP callers should supply absolute paths.

| Input | Output | Runtime |
|---|---|---|
| [PCB](examples/header.toml) | Rectangular two-layer board, mounting holes, pin headers, declared front copper traces and keepouts | Rust |
| [Backplate](examples/board-plate.toml) | STEP plate matching the board mounting pattern | Rust |
| [Bracket](examples/bracket.toml), plate | Solids with optional holes, bosses, pockets and bracket rib | CadQuery |
| Shaft, gear, bearing mount, fastener | Stepped cylinder, sampled involute gear, bored block or simplified screw envelope | CadQuery |
| Enclosure | Tray, posts, lid, board, declared component envelopes and selected wall openings | CadQuery |
| Assembly | Translated single-solid STEP parts with pairwise volume interference detection | CadQuery |

`cadproof fix design.toml new-dir` changes conflicting screw-hole diameters to ISO 273 medium clearance in a generated copy. The original stays unchanged. Use only when the medium series is intended.

KiCad coordinates in design TOML are millimeters from the bottom left, with Y up. Import supports one rectangular Edge.Cuts outline and round drills in MountingHole footprints. Component envelopes use board-axis dimensions centered on footprint origins. Generated headers use 1 mm drills and 1.7 mm pads. Specify tracks explicitly or enable two-layer autorouting. Review pin assignments, keepouts and board rules in KiCad. With a compatible `kicad-cli` on PATH, run `cadproof drc board.kicad_pcb` or `cadproof erc circuit.kicad_sch`.

## Local playground and tests

```sh
cargo test --locked
target/hw/bin/python bench/smoke.py
target/hw/bin/python bench/device.py
rustup target add wasm32-unknown-unknown
sh playground/build.sh
python3 -m http.server 8733 --bind 127.0.0.1 --directory playground
```

Open [the playground](http://127.0.0.1:8733/) to generate a STEP plate locally. The 50 CLI cases exercise geometry, ISO fits, PCB mounting patterns, repairs and assemblies. They measure the software independently of any language model.

![ci](https://github.com/aishasalim/cadproof/actions/workflows/ci.yml/badge.svg)

## Generate a mounting plate

Try this in Claude Code with the plugin or MCP server enabled.

> Make a 90 × 60 × 3 mm PCB mounting plate with four M3 clearance holes centered 5 mm from each adjacent edge. Save as backplate.step and report the hole diameter.

The agent supplies dimensions in one tool call. Rust selects Ø3.4 mm from the ISO 273 medium series, builds the solid, then reads back the STEP geometry to check hole count, centers and diameters. The output is a [STEP solid](examples/backplate.step) with the XY origin at the plate center and the bottom at Z = 0.

From a checkout, run the same example with the [TOML input](examples/backplate.toml).

```sh
cargo build --release --locked
./target/release/cadproof plate examples/backplate.toml backplate.step
```

Use `pitch = [80, 50]` for centered X and Y hole spacing or `inset = 5` for equal distances from the edges. All lengths are in mm. Generation requires a new file and rejects intersecting holes or edges. It does not establish manufacturing margins, load capacity or actual PCB alignment.

## Install the CLI and MCP server

Paste this to your agent:

> Install cadproof from https://github.com/aishasalim/cadproof and register it as an MCP server. Read AGENTS.md first.

Or do it yourself (macOS, Linux):

```sh
curl -fsSL https://raw.githubusercontent.com/aishasalim/cadproof/main/install.sh | sh
claude mcp add --scope user cadproof -- ~/.local/bin/cadproof mcp
```

Windows: download the archive from [Releases](https://github.com/aishasalim/cadproof/releases). From source: `cargo install --git https://github.com/aishasalim/cadproof`.

<details><summary>Other MCP clients</summary>

Any client that starts stdio servers:

```json
{ "mcpServers": { "cadproof": { "command": "/absolute/path/to/cadproof", "args": ["mcp"] } } }
```

</details>

## Check a real part

From the repository root, inspect the [sample plate](tests/plate.step) exported by build123d and check it against [its design requirements](examples/plate.toml).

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
| `stack` | 1D tolerance stack: worst case, RSS, Monte Carlo, largest contributor |
| `bolt`, `shear` | Preload, torque, joint separation, bolt shear, plate bearing (ISO 898-1) |
| `beam`, `plate`, `column` | Bending, deflection, stress concentration at a hole, buckling |
| `shaft`, `bearing` | Goodman fatigue and yield, ISO 281 L10 life |
| `derate` | Electrical part stress against its rating |

Tools: `cadproof_diff`, `cadproof_design`, `cadproof_plate`, `cadproof_schema`, `cadproof_inspect`, `cadproof_check`. The same checks run in CI: `cadproof check project.toml part.step`.

## Limits

- The STEP reader handles one part per file and reads cylinders only. It does not check hole depth, position or edge distance.
- Strength checks use the numbers that the agent declares. They are closed-form calculations, not FEA, and are not compared with the model.
- It does not check GD&T or make drawings.
- Each result has a `basis` that names its method and what it leaves out.
- Reference values are re-typed, not copied from the paid standards. The ISO 286 values agree with two independent open data sets. Check the current standard before production.

**A pass is not a safety approval.** A qualified person must review any design that can hurt someone.

## Contribute

Good first checks: countersinks, keyways, O-ring grooves, sheet-metal bends, 3D-print clearances, hole edge distance. See [AGENTS.md](AGENTS.md). MIT license.

MCP Registry identifier — `mcp-name: io.github.aishasalim/cadproof`
