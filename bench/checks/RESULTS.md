# Claude with and without Cadproof

Each cell shows **without tools → with Cadproof MCP**. A correct answer needs the right verdict and all requested numbers within 0.1% of the reference. Each of the 12 cases ran twice per model and condition.

| Model | Fits /6 | Beams /6 | Bearings /6 | Thermal /6 | Total /24 |
|---|---:|---:|---:|---:|---:|
| Haiku | 6 → 6 | 6 → 6 | 5 → 6 | 6 → 6 | 23 → 24 |
| Sonnet | 6 → 6 | 6 → 6 | 6 → 6 | 6 → 6 | 24 → 24 |
| Opus | 6 → 6 | 6 → 6 | 6 → 6 | 6 → 6 | 24 → 24 |

## Decisions, precision and usage

Each row covers two 12-case sessions. Seconds include Claude CLI startup and any tool calls. Strict format also requires exactly the requested array length.

| Model | Mode | Verdict /24 | Verdict + 0.1% | Verdict + 0.001% | Strict format + 0.1% | Output tokens | Seconds |
|---|---|---:|---:|---:|---:|---:|---:|
| Haiku | Direct | 24 | 23 | 20 | 21 | 15,387 | 66.22 |
| Haiku | MCP | 24 | 24 | 24 | 24 | 3,489 | 18.39 |
| Sonnet | Direct | 24 | 24 | 24 | 24 | 4,474 | 29.29 |
| Sonnet | MCP | 24 | 24 | 24 | 24 | 2,347 | 14.43 |
| Opus | Direct | 24 | 24 | 24 | 24 | 4,586 | 39.43 |
| Opus | MCP | 24 | 24 | 24 | 24 | 2,153 | 18.83 |

## Individual tasks

Scores out of two. Target arrays start with the required verdict. See [case inputs and units](cases.py).

| Case | Target | Haiku | Sonnet | Opus |
|---|---|---:|---:|---:|
| F1 fit | fail, -35, -1 | 2 → 2 | 2 → 2 | 2 → 2 |
| F2 fit | pass, 25, 89 | 2 → 2 | 2 → 2 | 2 → 2 |
| F3 fit | fail, -18, 23 | 2 → 2 | 2 → 2 | 2 → 2 |
| B1 beam | fail, 48.1131, 0.7270811 | 2 → 2 | 2 → 2 | 2 → 2 |
| B2 beam | pass, 67.09157, 0.6015145 | 2 → 2 | 2 → 2 | 2 → 2 |
| B3 beam | pass, 103.8649, 1.442438 | 2 → 2 | 2 → 2 | 2 → 2 |
| L1 bearing | fail, 3803.965 | 1 → 2 | 2 → 2 | 2 → 2 |
| L2 bearing | pass, 3610.367 | 2 → 2 | 2 → 2 | 2 → 2 |
| L3 bearing | pass, 6240.601 | 2 → 2 | 2 → 2 | 2 → 2 |
| T1 thermal | fail, 77.11, 50.75191 | 2 → 2 | 2 → 2 | 2 → 2 |
| T2 thermal | pass, 69.48, 63.50571 | 2 → 2 | 2 → 2 | 2 → 2 |
| T3 thermal | pass, 76.27, 41.08849 | 2 → 2 | 2 → 2 | 2 → 2 |

## STEP defect detection

One exported plate per row. Both checks use the same STEP file. The last column adds a 0.1 mm radial limit at each of four specified centers.

| Plate | Expected | Size and count | With XY positions |
|---|---|---|---|
| nominal | Pass | Pass | Pass |
| reverse | Pass | Pass | Pass |
| inside | Pass | Pass | Pass |
| boundary | Pass | Pass | Pass |
| missing | Fail | Fail | Fail |
| extra | Fail | Fail | Fail |
| undersize | Fail | Fail | Fail |
| oversize | Fail | Fail | Fail |
| shift | Fail | Pass | Fail |
| wrong pitch | Fail | Pass | Fail |
| one moved | Fail | Pass | Fail |
| diagonal | Fail | Pass | Fail |
| outside | Fail | Pass | Fail |
| rotated | Fail | Pass | Fail |
