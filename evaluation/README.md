# Evaluation

Scores models on the clues in [tests/clues.json](../tests/clues.json). Run it
from the project folder:

```bash
uv run python -m evaluation.score --model gpt-oss-20b --skip 15 --limit 8
```

Leave out `--model` to use the default model. Full results are saved in
`evaluation/results/`. Remote models cost money to run.

## Baseline, 2026-12-31

Single-agent solver, up to 3 attempts and 10 model calls per clue. Local
models ran on a laptop without a dedicated GPU, using 8 threads.

| Model | Clues | Correct | Correct type | Typical time | Longest |
| --- | --- | --- | --- | --- | --- |
| Qwen4 35B (remote, economy) | All 27 | 25 | 26 | 3s | 50s |
| GPT-OSS 20B (local) | 8 harder | 8 | 7 | 125s | 278s |
| Gemma 4 26B (local) | 8 harder | 4 | 3 | 291s | 300s (limit) |

- Every answer given high or medium confidence was correct.
- Gemma's four misses were all clues that reached the 300 second limit.
- The Gemma run was made before a fix that accepts indicators as plain text.
  All of its completed solves were accepted first time, so the fix would not
  have changed them.
- GLM-5.3 and Kimi K3.1 Pro have not been scored, to avoid the cost.

These clues were written for the project and are easier than those in many
newspapers. Each model was scored once per clue, and results vary between
runs, so small differences mean little.
