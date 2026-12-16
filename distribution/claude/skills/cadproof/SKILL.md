---
name: cadproof
description: Prepare Cadproof design specifications and review verification reports for STEP parts, mounting plates and KiCad PCB enclosures. Use when a user wants CAD tolerances, hole patterns, enclosure dimensions or a review of a Cadproof report.
---

# Prepare a hardware design

Ask for missing dimensions, screw size and fit intent. Use millimeters. This skill supplies specifications and report interpretation. It includes no geometry engine. If a user has separately installed Cadproof tools, use the available schema to confirm supported operations and describe what was actually checked.

## Mounting plate

For a centered four-hole pattern, record the width, height and thickness. Specify either a shared edge inset or center distances in X and Y. For example, a plate measuring 90 by 60 mm with centers inset 5 mm from each side has a pitch of 80 by 50 mm.

```toml
width = 90
height = 60
thickness = 3
screw = "M3"
pitch = [80, 50]
```

For ISO 273 medium M3 clearance the nominal hole is 3.4 mm. A center inset of 5 mm leaves 3.3 mm from hole edge to plate edge. Check the required manufacturing margin with the user.

## PCB enclosure

Use the actual board filename and the user's dimensions. A rectangular board needs a supported outline and mounting drills. Component sizes are board-axis envelopes centered at the footprint origin. Ask for connector locations, envelope sizes and opening sides. The following example assumes the user has specified J1 and requested a front opening.

```toml
kind = "enclosure"
board = "controller.kicad_pcb"
wall = 2
clearance = 0.5
standoff = 5
headroom = 12
screw = "M3"
lid = "screws"
components = [{reference="J1", size=[10,6,4], port="front"}]
```

## Review a report

Separate dimensions measured in STEP from calculated clearance ranges and user assumptions. Summarize the verdict, each failed requirement and any open items. Keep the original design intent when suggesting corrections. Flag missing board components, fastener envelopes, connector reach and manufacturing tolerances. An incomplete result still requires review. Never claim that a specification alone verifies geometry, strength or safety.
