# cadproof

**Vibecode CAD. Let your agent prove that the parts fit.**

An MCP server that checks AI-written CAD against engineering standards. It reads the holes and shafts from the exported STEP file itself, so the agent cannot pass with numbers that the model does not have. One Rust binary. No Python, no CAD kernel, no network.

![ci](https://github.com/aishasalim/cadproof/actions/workflows/ci.yml/badge.svg)

## Install

Paste this to your agent:

> Install cadproof from https://github.com/aishasalim/cadproof and register it as an MCP server. Read AGENTS.md first.

Or do it yourself (macOS, Linux):

```sh
curl -fsSL https://raw.githubusercontent.com/aishasalim/cadproof/main/install.sh | sh
claude mcp add --scope user cadproof -- ~/.local/bin/cadproof mcp
```

Windows: download the archive from [Releases](https://github.com/aishasalim/cadproof/releases). From source: `cargo install --git https://github.com/aishasalim/cadproof`.

<details><summary>Other MCP clients, and the Claude Code plugin</summary>

Any client that starts stdio servers:

```json
{ "mcpServers": { "cadproof": { "command": "/absolute/path/to/cadproof", "args": ["mcp"] } } }
```

Claude Code plugin (skill and server; the binary must be on PATH):

```
/plugin marketplace add aishasalim/cadproof
/plugin install cadproof@cadproof
```

</details>

The agent also needs a library that writes STEP, such as [build123d](https://github.com/gumyr/build123d) or CadQuery.

## What happens

You ask:

> can you vibecode me a CAD model? a small aluminium wall bracket plate that holds a 10 mm axle, the axle must turn freely. 4 M6 screws to the wall.

The agent writes the model, exports `bracket.step`, declares what it meant, and calls `cadproof_check`:

```toml
[[hole]]
name = "Wall screws"
purpose = "clearance"
size = "M6"
count = 4

[[fit]]
name = "Axle bore"
diameter = 10
hole = "H8"
shaft = "f7"
want = "clearance"
```

It gets measured facts back:

```
fit   10 H8/f7: make hole 10.000 to 10.022 mm, shaft 9.972 to 9.987 mm; clearance 13 to 50 um
hole  M6 clearance: model has 4 holes from 6.4 to 7 mm, declared 4
```

The verdict is `pass`, `fail` with a fix, or `incomplete` with every hole and shaft that nobody declared. On a fail, the agent corrects the model and checks again.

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

Tools: `cadproof_schema`, `cadproof_inspect`, `cadproof_check`. The same checks run in CI: `cadproof check project.toml part.step`.

## Limits

- The STEP reader handles one part per file and reads cylinders only. It does not check hole depth, position or edge distance.
- Strength checks use the numbers that the agent declares. They are closed-form calculations, not FEA, and are not compared with the model.
- It does not check GD&T or make drawings.
- Each result has a `basis` that names its method and what it leaves out.
- Reference values are re-typed, not copied from the paid standards. The ISO 286 values agree with two independent open data sets. Check the current standard before production.

**A pass is not a safety approval.** A qualified person must review any design that can hurt someone.

## Contribute

Good first checks: countersinks, keyways, O-ring grooves, sheet-metal bends, 3D-print clearances, hole edge distance. See [AGENTS.md](AGENTS.md). MIT license.
