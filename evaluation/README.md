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

## After the anagram fixes, 2027-01-02

ARMOURED CAR was added, making 28 clues. Wrong anagrams now get a clearer
explanation, word breaks are checked, and an anagram's indicator cannot be part
of its letters.

| Model | Clues | Correct | Correct type | Typical time | Longest |
| --- | --- | --- | --- | --- | --- |
| Qwen4 35B (remote, economy) | All 28 | 27 | 27 | 2s | 36s |

- The miss was PLOT (low confidence). Every high and medium confidence answer
  was correct.
- A run minutes earlier, before the explanation was also added to rejected
  submissions, scored 25. It missed MAID, PLOT and BYE. BYE was given as BUY
  with medium confidence, and varies from run to run with the old code too.
- The local models have not been rerun.

## Limits

These clues were written for the project and are easier than those in many
newspapers. Each model was scored once per clue, and results vary between
runs, so small differences mean little.
