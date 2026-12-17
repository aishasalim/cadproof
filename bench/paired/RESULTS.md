# Recorded results

Times are median seconds per model call. Tokens and reported USD are totals per row. Scoring and Cadproof execution are excluded.

| Experiment | Model | Mode | Passed | Invalid output format | Seconds | Output tokens | USD |
|---|---|---|---:|---:|---:|---:|---:|
| 10 per call | claude-haiku-5-5 | direct | 60/60 | 0 | 18.28 | 24323 | 0.0187 |
| 10 per call | claude-haiku-5-5 | cadproof | 60/60 | 0 | 12.03 | 14239 | 0.0137 |
| 10 per call | claude-sonnet-5-5 | direct | 60/60 | 0 | 6.20 | 5952 | 0.1991 |
| 10 per call | claude-sonnet-5-5 | cadproof | 60/60 | 0 | 3.77 | 3065 | 0.1710 |
| 10 per call | claude-opus-5-5 | direct | 60/60 | 0 | 6.54 | 4310 | 0.3174 |
| 10 per call | claude-opus-5-5 | cadproof | 60/60 | 0 | 2.30 | 1384 | 0.2604 |
| 10 per call | mlx-community/Qwen2.5-0.5B-Instruct-4bit | direct | 0/60 | 60 | 3.55 | 4966 | — |
| 10 per call | mlx-community/Qwen2.5-0.5B-Instruct-4bit | cadproof | 0/60 | 60 | 3.13 | 4770 | — |
| Single | mlx-community/Qwen2.5-0.5B-Instruct-4bit | direct | 0/30 | 30 | 0.30 | 9982 | — |
| Single | mlx-community/Qwen2.5-0.5B-Instruct-4bit | cadproof | 0/30 | 30 | 0.27 | 5615 | — |
| Single with example | mlx-community/Qwen2.5-0.5B-Instruct-4bit | direct | 0/30 | 4 | 0.09 | 4597 | — |
| Single with example | mlx-community/Qwen2.5-0.5B-Instruct-4bit | cadproof | 2/30 | 8 | 0.10 | 5675 | — |
