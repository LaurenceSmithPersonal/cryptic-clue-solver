Webpage to help people solve cryptic crossword clues.  
It doesn't immediately give the answer, but gives hints to help the user work out the answer themselves.  
Uses a html / javascript front end and a python backend.  
This is built as a way to practice using agentic AI and LangChain/LangGraph.   

**Status:** in development. The web app gives step-by-step hints. Chat is not
built yet. See [scope.md](scope.md) for the aims
and [plan.md](plan.md) for progress.

## Setup

You need [uv](https://docs.astral.sh/uv/), and at least one of:

- [Ollama](https://ollama.com), to run a model on your own computer
- a [Hugging Face](https://huggingface.co/settings/tokens) token, to use a
  remote model (usage is charged)

From the project folder:

1. Install the dependencies and the thesaurus:

   ```bash
   uv sync
   uv run python -m wn download "oewn:2025+"
   ```

2. For the default local model, download it (13 GB) and make sure Ollama is
   running:

   ```bash
   ollama pull gpt-oss:20b
   ```

3. For remote models, copy the example settings file, then add your token to the
   copy as `HF_TOKEN`:

   ```bash
   mkdir -p ~/.config/cryptic-clue-solver
   cp -n .env.example ~/.config/cryptic-clue-solver/.env
   chmod 600 ~/.config/cryptic-clue-solver/.env
   ```

## Run the web app

```bash
uv run cryptic-clue-solver-web
```

Open <http://localhost:8000>. Only this computer can reach it. Press Ctrl+C in
the terminal to stop it.

Enter a clue, then reveal one hint at a time. You can cancel a solve, set its
time limit, or add letters as you find them. To use another port, set
`WEB_PORT`.

## Solve a clue from the command line

The command prints the full solution, **including the answer**. Put the letter
count in brackets at the end of the clue:

```bash
uv run cryptic-clue-solver "Pain felt by some teachers (4)"
```

| Option | Purpose |
| --- | --- |
| `--model hf-economy` | Choose a model. The default is `gpt-oss-20b`. |
| `--letters "A__E"` | Give known letters, with `_` for each gap. |

If the clue contains `"`, `$` or `!`, put single quotes around it instead.

| Model | Runs on |
| --- | --- |
| `gpt-oss-20b` | Your computer |
| `gemma4-26b` | Your computer (download with `ollama pull gemma4:26b`, 18 GB) |
| `hf-economy` | Hugging Face, lowest cost |
| `hf-balanced` | Hugging Face, medium cost |
| `hf-premium` | Hugging Face, highest cost |

Local models can take several minutes per clue without a graphics card.
`hf-economy` usually takes a few seconds. Nothing is shown until solving
finishes; press Ctrl+C to stop.

In the result, `status` shows whether the solution passed the checks and
`confidence` shows how likely it is to be right.

## Debug in VS Code

1. Install the Python extension and open the project folder.
2. Set a breakpoint, for example in `propose` in
   [graph.py](src/cryptic_clue_solver/solver/graph.py) or `verify` in
   [verification.py](src/cryptic_clue_solver/solver/verification.py).
3. Open **Run and Debug**, choose **Solve a clue** and press F5.
4. Enter the clue, choose a model and enter any known letters.

To debug the web app instead, choose **Run the web app**.

LangGraph runs the solver's steps itself, so set a breakpoint in each step you
want to see and press F5 to move between them.

## Test

```bash
uv run pytest           # quick tests, no model needed
uv run pytest -m live   # also needs Ollama and a Hugging Face token
```

See [evaluation/README.md](evaluation/README.md) to score models on clues with
known answers.
