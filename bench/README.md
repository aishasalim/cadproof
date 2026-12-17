# Benchmarks

[CadQuery vs Cadproof on six STEP designs](geometry/README.md)

See the [paired model results, enclosure revisions and routing tests](paired/README.md).

## Plate benchmark

One run per model with the same four requests in a single prompt. Each model returns a JSON array. The evaluator checks dimension conversion, screw choice and pitch, then generates matching STEP files with Cadproof and checks hole count, diameter and coordinates with Cadproof’s reader. Invalid batches score zero. This small test does not measure autonomous design ability or improvement over an unassisted baseline.

| Model | Passed | Wall time (s) | Output tokens |
|---|---:|---:|---:|
| Claude Haiku 5.5 | 4/4 | 4.97 | 773 |
| Claude Sonnet 5.5 | 4/4 | 3.15 | 278 |
| Claude Opus 5.5 | 4/4 | 3.31 | 277 |
| Qwen2.5 0.5B Instruct, MLX 4-bit | 0/4 | 2.22 | 187 |

[Prompt and evaluator](models.py) · [Recorded replies](plate-results.jsonl)

Qwen returned incompatible field names and string values for numeric fields. Times include CLI startup or local model loading and exclude geometry evaluation. Model token accounting differs by runtime. The Claude commands use your configured account and may incur charges. The MLX example downloads weights on first use.

```sh
cargo build --release --locked
python3 bench/models.py haiku sonnet opus
uv run --no-project --with mlx-lm python bench/models.py mlx:mlx-community/Qwen2.5-0.5B-Instruct-4bit
```

For deterministic tests without model calls, use the hardware environment and run `python bench/smoke.py` and `python bench/device.py`.
