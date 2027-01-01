# Cryptic Clue Solver: Scope

## Purpose

A web page that helps people solve cryptic crossword clues themselves. It gives
hints that build up gradually, and reveals the answer only when the user asks
for it.

The project is also a way to practise agentic AI with LangChain and LangGraph.
Where two designs would work equally well for the user, prefer the one that
teaches more.

## Users

- **Now:** one user, running the app locally.
- **Later:** a public website. This is not part of the first version, but the
  design should not make it difficult (see [Constraints](#constraints)).

## First version

### Input

- Clue text and letter count, including multi-word answers such as `(3,5)`.
  Required.
- Known letters from crossing answers, such as `A__L_`. Optional, and can be
  updated later in the session.
- Choice of model.

### Hints

The user reveals one hint at a time, from weakest to strongest:

1. **Clue type:** for example anagram, container, hidden word or double
   definition.
2. **Definition:** which part of the clue is the definition.
3. **Indicators:** which words signal the wordplay, and what they signal.
4. **Wordplay:** how the parts fit together, without giving the answer.
5. **Answer:** the solution with a full explanation.

### Chat

- The user can ask follow-up questions or test a theory at any point, such as
  "is 'broken' an anagram indicator?".
- Chat must not reveal the answer, or anything from a later hint, unless the
  user explicitly asks for it.
- Chat remembers the clue, the hints already shown and the conversation so far.

### Uncertainty

- Each solution has a confidence level, based on checks where possible and not
  only on the model's own opinion.
- When confidence is low, the app still gives hints but warns that they may be
  wrong and suggests adding known letters.

### Solving

The app works out the answer and wordplay before giving hints, so that the
hints are consistent with each other. The agents have these tools:

| Tool | Purpose |
| --- | --- |
| Letter checkers | Verify anagrams, hidden words, reversals, letter counts and known-letter patterns in Python |
| Word list | Find words that match a length and pattern |
| Thesaurus | Find synonyms for definitions and parts of the wordplay |
| Cryptic reference lists | Look up common indicators and abbreviations, such as "sailor" = AB or TAR |

### Models

The user can choose a local model through Ollama or a remote model through
Hugging Face Inference Providers. The model list is kept in configuration so
that it is easy to change.

Starting options for Hugging Face:

| Tier | Model | Approx. cost per 1M tokens (input / output) |
| --- | --- | --- |
| Economy | `Qwen/Qwen4-35B-A3B` | $0.06 / $0.10 |
| Balanced | `zai-org/GLM-5.3` | $0.50 / $1.50 |
| Premium | `moonshotai/Kimi-K3.1-Pro` | $1.00 / $5.00 |

Prices are from the Hugging Face router on 2026-12-31 and vary by provider. All
three were listed with tool calling and structured output. The tiers are based
on price. Only the economy model has been scored on cryptic clues so far (see
[evaluation/README.md](evaluation/README.md)), and further results may change
the choices.

Local models must support tool calling. The development machine has 61 GB of
RAM and no dedicated GPU, so local models are slower. The default local model is
`gpt-oss-20b`, chosen by testing.

### Command line

A command solves one clue and prints the full result, including the answer. It
is for developing and debugging the solver, including stepping through it in
VS Code. It does not give hints one at a time; that is what the web app is for.

### Other items  
The web app should also have pages which explain:  
- the different clue types with examples
- the cryptic reference list

## Learning goals

| Concept | Where it is used |
| --- | --- |
| Graph workflows | Propose a solution, verify it, and retry if it fails |
| Tool-calling agents | Agents decide which of the solving tools to use |
| Multiple agents | A supervisor coordinates specialists for different clue types |
| Memory | Saved state for each clue's hints and chat |
| Evaluation | Tracing runs and comparing models on a test set |

Start with a single agent and measure it before adding specialists, so that
the effect of multiple agents can be seen.

## Success criteria

- **Solve accuracy:** measured for each model on a fixed set of clues with
  known answers, covering all the main clue types. The target is at least 90%
  of answers correct, and at least 95% of high-confidence answers correct.
- **Hint quality:** hints are correct, useful and do not reveal the answer
  early. Leaks of the answer's text are checked automatically; quality is
  reviewed on a sample.
- **Learning:** every concept in the table above is used in working code.
- **Usefulness:** the app helps with real crosswords in everyday use.

## Constraints

- Python back end; simple HTML, CSS and JavaScript front end.
- Coding, testing and packaging standards are in [CLAUDE.md](CLAUDE.md).
- To keep public hosting possible:
  - API keys stay on the server and out of the repository.
  - Each session's state is separate from other sessions.
  - The answer is not sent to the browser until the user reveals it.
  - Each clue has a limit on retries and model calls, to control cost.
- Word lists, reference data and test clues must have licences that allow
  their use here, including in a public repository if it becomes one. Sources
  and licences are listed in
  [SOURCES.md](src/cryptic_clue_solver/data/SOURCES.md).
- The user must be able to cancel the solving process at any point to prevent it taking too long.
- The user should also be able to set a solving / help cut off time in seconds. After this time the solving should be cancelled and an appropriate message shown to the user.  

## Out of scope for the first version

- Public hosting, user accounts, rate limiting and billing
- Explaining a clue when the user already has the answer
- Reading clues from photos
- Solving or displaying whole crossword grids
- Setting new clues
- Training or fine-tuning models
- Languages other than English

## Open questions

- How long a user will accept waiting for the first hint, particularly with
  local models.
