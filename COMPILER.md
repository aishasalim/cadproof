# Hardware compiler

Use the [device template](examples/device.toml) for a rectangular adapter with single-row headers on 2.54 mm pitch. A natural-language brief goes to your coding agent. The CLI and MCP tool take explicit TOML. Omit the sample thermal, structural and cost inputs unless they apply to your design.

## Revisions and repair

Each build stores `requested.toml`, effective `design.toml` and `verification.json`. The revision command reads a previous build or device TOML and merges a partial TOML patch. Tables merge by key, arrays replace the whole previous array. In MCP, pass the previous directory in `base_dir`, the patch in `design_toml` and a new `output_dir`. No cloud memory or database is needed.

Allow bounded correction by adding the following top-level table to a device design.

```toml
[repair]
max_wall = 2.5
max_headroom = 12
```

A specified cap authorizes an increase up to that limit and one more dimension check. The wall minimum is FDM line width times perimeter count. Headroom must accommodate installed heights and clearance. Header openings reserve another 0.1 mm above the cutout, a geometric allowance only. A cap takes precedence over `--fix`. Without caps, use `cadproof fix input.toml output` or `cadproof revise base patch.toml output --fix` for those corrections. Unresolved dimensions produce `dimensions.svg`. A repair does not change pin assignments, operating limits or loads.

Compare working files with a commit from the repository root.

```sh
cadproof diff HEAD:examples/device.toml examples/device.toml
cadproof diff old.step new.step
```

STEP differences cover cylindrical features only. A moved feature appears as a removal and an addition. PCB diffs cover outline dimensions, mounting drills and footprint origins. Use design TOML diffs for net changes.

## Routing and components

`[pcb]` specifies board dimensions, mounting drills, headers and keepouts in mm from the lower left. Header positions refer to pin 1. The enclosure accounts for the offset to the center of each header body. `[case].ports` selects wall openings. Check access and plug travel yourself.

`autoroute = {width=0.25,clearance=0.25,zone="GND"}` selects a greedy two-layer Manhattan router. Nets route in name order, connecting consecutive pins with A* on a 1 mm grid augmented by exact pad coordinates. The search reserves clearance around existing copper, pads, holes, keepouts and edges. A through via measures 0.8 mm with a 0.4 mm drill. The optional via cost defaults to 6 mm of equivalent trace length. The optional zone defines a backside pour. See the [crossing example](examples/crossing.toml).

Limits include 250 mm per side, 64 pads and 64 keepouts. Routing can fail even when a different net order would work. The output is a PCB layout without a schematic. Refill zones, run KiCad DRC, inspect signal integrity, confirm the circuit and verify all footprints before fabrication. Through-hole leads, drill tolerances and connector mating are outside the mechanical model.

`cadproof components` gives the library and manufacturer references. Add a top-level module before the first table in a device spec, or as a revision patch.

```toml
modules = [{part="wroom32e", at=[34,23], height=4}]
```

These are axis-aligned mechanical envelopes centered at the supplied XY coordinates. Specify the actual installed height, including any mounting hardware. They do not add holes, electrical footprints, antenna keepouts or connections. See the [Raspberry Pi Pico](https://pip-assets.raspberrypi.com/categories/610-raspberry-pi-pico/documents/RP-008308-DS-1-pico-product-brief.pdf), [Arduino Nano](https://docs.arduino.cc/resources/datasheets/A000005-datasheet.pdf) and [ESP32-WROOM-32E](https://www.espressif.com/sites/default/files/documentation/esp32-wroom-32e_esp32-wroom-32ue_datasheet_en.pdf) drawings.

## Analysis

- Run `cadproof schema` to see individual checks. A device can use `[[analysis.beam]]` and other engineering sections. Beam bending is a closed-form estimate for a declared member. No structural mesh is generated.
- `[[analysis.thermal]]` models one thermal resistance with constant power and ambient temperature. Supply both capacity and time for a transient estimate starting at ambient. The verdict uses the steady-state limit.
- `[[analysis.manufacturing]]` compares an FDM wall with a perimeter requirement, CNC inside radius with cutter radius, sheet bend radius with a material-specific thickness ratio, or mold draft with a declared minimum. Only the device FDM wall is populated automatically.
- `[cost]` ranks stocks using solid tray and lid volume, density, price per kg, board and hardware costs and amortized setup. Savings are relative to the first stock. All prices must share a currency. The cheapest stock still needs material qualification.
- Run `cadproof design examples/motion.toml slide` for an intentional interference failure. The example samples a translated part at 12 positions, including endpoints. It stops at the first sampled overlap above 0.000001 cubic mm. A red overlay marks the first pair’s common solid. Motion between samples, contact without penetration and rotation remain unchecked.

![Collision projected onto the XY plane](examples/collision.png)
