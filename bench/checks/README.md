# Does asking Claude to use Cadproof help?

[Comparison by model and task](RESULTS.md) · [Prompts and answers](cases.py) · [Recorded responses and tool calls](runs.jsonl)

In this run, the largest difference was Haiku’s output usage. It used 15,387 tokens directly and 3,489 with MCP across both batches. All three models made every pass/fail decision correctly. Haiku’s first direct estimate for L1 was 3,808.38 hours against a reference of 3,803.97. Both are below the requested 4,000 hours.

Each model received a batch of 12 engineering cases in two fresh sessions per condition. The second trial reversed both case and condition order. Direct sessions disabled tools. Assisted sessions explicitly asked Claude to call the local `cadproof_check` MCP tool. The collector checks the tool name and records the input and success flag. Replay requires a successful call with the same parsed TOML and verifies the prompt hash. No STEP file enters this experiment.

The cases cover signed ISO fit clearances in µm, beam stress in MPa and deflection in mm, bearing life in hours, and steady and transient temperatures in °C. Reference answers use three fixed fit fixtures and separate Python calculations for the other nine cases. The Rust implementation must agree with those reference values before model scoring.

The main score requires a correct boolean verdict and all required values within 0.1% relative error. Extra trailing values are ignored for this score. The report also shows verdicts alone, a tighter numerical threshold and an exact array length check. Neither threshold is a manufacturing tolerance. One Markdown code fence is accepted. Invalid JSON loses the batch.

The 144 answers come from just 12 Claude CLI sessions. Tasks in a batch share context and timing. Output tokens include tool requests and exclude inputs such as MCP results. Timing includes CLI startup. Results describe these specific prompts and models with structured inputs. They do not measure unprompted tool discovery, CAD generation or physical accuracy.

## STEP defect detection

A separate deterministic test exports 14 plates with CadQuery and runs the CLI twice on each file. Both runs ask for four M3 clearance holes. One also specifies XY targets and a radial tolerance. This isolates the effect of declaring the pattern. These are synthetic fixtures with known errors. The test uses no language model.

## Replay

Run from the repository root with Python 3.12 in a virtual environment.

```sh
cargo build --release --locked
python -m pip install -r requirements-hardware.txt
python bench/checks/report.py
```

For a new live run with a signed-in Claude CLI, use the following commands. Collection consumes model quota and resumes existing files. Use a fresh file for each experiment.

```sh
python bench/checks/collect.py target/claude-checks.jsonl
python bench/checks/report.py target/claude-checks.jsonl
```
