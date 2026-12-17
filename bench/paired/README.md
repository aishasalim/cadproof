# Does Cadproof keep parts aligned after edits?

[revisions.py](revisions.py) starts from the [four-wire adapter](../../examples/device.toml). It widens the case, raises the PCB, thickens the walls and tries to lower the lid too far. It checks that the failed build produces feedback and no STEP file, retries with repair enabled, then reverses the changes.

Across nine accepted builds the width went from 87.8 to 92.2 mm and back. The PCB file stayed byte-identical. The test reopens STEP files and checks all four board holes and four lid holes against the enclosure, plus two cutouts against the connector models. The measured offsets stayed below 0.001 mm. This measures digital geometry on one scripted design. It does not establish printer accuracy, plug access, or whether a model will choose the right edits in conversation.

## Model comparison

[Full results](RESULTS.md) · [Prompts and reference values](tasks.py) · [Recorded replies](runs.jsonl)

Haiku, Sonnet and Opus each passed 60/60 in both modes. Haiku used 14,239 output tokens with Cadproof versus 24,323 directly. These tasks showed lower model output usage and no accuracy gain for Claude. The 0.5B Qwen model failed every batch on format. With individual prompts and a format example it passed 2/30 assisted and 0/30 directly.

Each model saw 30 tasks twice, reversing task and mode order on the second trial. Three batches of ten cover plates, ISO fits, thermal estimates, beams, stepped shafts and PCB coordinates. A malformed response loses the whole batch. The two extra Qwen trials use one call per task, once per mode. Local timings include loading on the first call. Reported costs come from the Claude CLI.

Direct answers are arrays of final values. In assisted mode a fixed Python adapter turns model-supplied parameters into CLI inputs. Both parameters and computed results must match the fixtures within 0.1% relative or 0.000001 absolute tolerance. CadQuery reads STEP geometry, including its own shaft exports. KiUtils reads board files. Only the assisted arm creates files. The experiment does not test MCP discovery, autonomous tool use or end-to-end latency.

## Routing

[25/25 fixtures](routes.json) connected across all four-wire permutations and one forced crossing, each run three times with identical PCB output per fixture. The checker tests connectivity, trace spacing and keepouts, then removes a via and introduces a short to verify detection. These small layouts still require KiCad zone refill and DRC.

## Replay locally

Run from the repository root with Python 3.12 in a virtual environment. Replay uses the saved responses and makes no model calls.

```sh
cargo build --release --locked
python -m pip install -r requirements-hardware.txt kiutils==1.4.8
python bench/paired/report.py
python bench/paired/score.py bench/paired/runs.jsonl --out target/scores.jsonl
python bench/paired/routing.py > target/routes.json
python bench/paired/revisions.py
```

For a fresh paid run with a signed-in Claude CLI, use `python bench/paired/collect.py haiku sonnet opus --out target/new.jsonl`. Score that file separately. For local Apple Silicon inference install mlx-lm and substitute `mlx:mlx-community/Qwen2.5-0.5B-Instruct-4bit` for the Claude aliases. Use separate output files for `--single --repeats 1` and its `--example` variant.
