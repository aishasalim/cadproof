# Six STEP designs, two backends

![First Haiku exports and output token totals](comparison.svg)

[Scores](RESULTS.md) · [Task text and prompts](collect.py) · [All model replies](runs.jsonl) · [Geometry checks](verify.py)

Inspired by [Sculta's head-to-head benchmark](https://github.com/wrong-nebula/sculta#benchmarks). The tasks, backends and scoring differ, so the scores cannot be compared across projects.

## What the models do

Each fresh Claude CLI session receives the same six briefs in one prompt. The tasks cover a mounting plate, a wider version preserving the original bolt pattern, an imperial plate, a stepped shaft, a centered collar with a reduced tip and an imperial shaft. Both prompts give the same clearances and unit conversion. The wider version includes the original dimensions in its brief.

* CadQuery answers are restricted Python expressions. The runner reads the syntax tree and calls only supported modeling operations with bounded literal arguments. It never executes a reply as Python.
* Cadproof answers are parameters for the plate and shaft generators. The runner validates the fields and invokes the release CLI. The plate generator runs in Rust. The shaft generator uses CadQuery.

Each model gets three independent calls per backend with alternating backend order and no error feedback. The 18 calls produce 108 design attempts. Pass@1 counts tasks passing on the first call. Pass@3 counts tasks passing on any call. These are six distinct designs per model, with correlated outcomes within each batch. The runner accepts a single Markdown code fence around the array. A malformed batch scores zero.

## What counts as a match

The runner imports each STEP export using CadQuery and Open Cascade. It checks validity and requires one solid. Reference solids are built separately from fixed dimensions with low-level boxes and cylinders. Plate Z is aligned to the base plane because the two generators use different Z origins. XY coordinates, shaft orientation and shaft Z are preserved.

IoU is the intersection volume divided by the union volume. A pass requires IoU ≥ 0.999999. Mean IoU includes all 18 attempts per row. The reader, reference and both shaft generators share a geometry kernel. This is a digital shape comparison on two supported part families. It cannot certify manufacturability.

Output tokens are the Claude CLI usage totals over all three calls for each row. The two output languages differ in verbosity. These figures exclude input tokens, engine execution and verification. They cannot establish cost savings or performance on arbitrary CAD. The models had no tools enabled, so this also leaves MCP tool selection untested.

## Reproduce

From the repository root with a Python 3.12 virtual environment, replay the published responses offline.

```sh
cargo build --locked --release
python -m pip install -r requirements-hardware.txt
python bench/geometry/verify.py
python bench/geometry/chart.py
```

For new paid calls, run `python bench/geometry/collect.py target/new-geometry.jsonl` with an authenticated Claude CLI. The collector resumes existing runs. In a separate checkout, replace `bench/geometry/runs.jsonl` with the new file to replay it. The CLI aliases can change over time. Each record stores the resolved model and a prompt hash.
