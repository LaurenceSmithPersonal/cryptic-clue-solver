# Cryptic Clue Solver: Plan

How to build what is described in [scope.md](scope.md).

**Status:** approved. Phases 1 and 2 (steps 1 to 6a) are complete.

## How to use this plan

- Work through the steps in order. Each one leaves the project working.
- A step is complete when its "Done when" is met and all tests pass. Then tick
  it here.
- Automated tests use fake models. Tests that need Ollama or Hugging Face are
  marked `live` and do not run by default.
- Before using a library, check its installed version with `uv pip list`.

## Design

### Overview

```text
Browser (HTML, CSS, JavaScript)
   |  JSON requests, plus a stream of progress and chat text
FastAPI
   |-- Sessions: solution, hints shown, running task
   |-- Solver graph:  propose -> verify -> done
   |                     ^         |
   |                     +- retry -+   (limited attempts)
   |-- Tutor graph:   chat, with memory
   |
   |-- Tools: letter checkers, word list, thesaurus, reference lists
   +-- Models: Ollama or Hugging Face, from configuration
```

### Main decisions

| Area | Decision | Reason |
| --- | --- | --- |
| Web framework | FastAPI | Async, so long solves can be streamed and cancelled |
| Front end | Static files served by FastAPI | No build step |
| Solution format | One Pydantic model with a field for each hint | Hints come from one solution, so they agree with each other |
| Verification | Python checks, not the model | Models are unreliable with letters |
| Hints | Built from the stored solution without another model call | Instant, and cannot drift from the solution |
| Memory | LangGraph checkpointer: in memory first, then SQLite | Teaches the concept simply, then survives restarts |
| Thesaurus | WordNet through the `wn` package | Works offline |
| Tracing | Choose in step 9: LangSmith (hosted) or Phoenix (local) | LangSmith sends clue and chat data to an outside service |

### Keeping the answer hidden

- The API returns only the hints revealed so far, never the whole solution.
- The tutor is told only what has been revealed, plus the user's own messages.
  It cannot leak an answer it has not been given.
- To test a user's theory, the tutor calls a tool that compares it with the
  hidden solution and returns a limited verdict.
- Tutor replies are checked for the answer before they are shown. This means
  chat text is held back until it has been checked.

### Confidence

Confidence is worked out from evidence: whether the length and known letters
fit, whether the wordplay check passed, and whether the definition is supported
by the thesaurus. The model's own opinion can lower it but not raise it.
Wordplay that Python cannot check, such as a double definition, is never rated
high on wordplay alone.

### Cancelling and time limits

- Each solve runs as a task that the user can cancel at any point.
- The user sets a time limit in seconds, which applies to solving and to chat
  replies. The server enforces it and sets a maximum.
- Both stop the model request itself, not just the display, so that a local
  model stops using the CPU.
- The user sees a different message for cancelled, timed out and failed.

### Project layout

```text
src/cryptic_clue_solver/
    config.py        settings and model list
    models.py        clue, solution and hint data types
    tools/           letters, word list, thesaurus, reference lists
    data/            word list, indicators, abbreviations, clue types
    llm.py           creates the chosen model
    cli.py           solves one clue from the command line
    solver/          solver graph, prompts, verification, specialists
    tutor/           chat graph and prompts
    hints.py         builds each hint from a solution
    sessions.py      session state, cancelling and time limits
    api.py           web routes
    static/          HTML, CSS and JavaScript
evaluation/          scripts that score models
tests/               tests and clues.json
```

## Steps

### Phase 1: Foundations

- [x] **1. Project setup.** Add dependencies, pytest configuration, the `live`
  marker, settings and `.env.example`. Make sure `.env` is ignored by git. .env is stored in ~/.config/cryptic-clue-solver. Refer to it here - don't copy it into the project
  - Done when: `uv run pytest` passes and settings load from the environment.
- [x] **2. Data types and letter checkers.** Clue parsing, including `(3,5)`
  and known letters such as `A__L_`. Checkers for anagram, hidden word,
  reversal, container, charade, deletion, acrostic, length and pattern.
  - Done when: the checkers confirm every suitable clue in
    [tests/clues.json](tests/clues.json) and reject wrong answers.
- [x] **3. Reference data.** Choose sources and record their licences in the
  repository. Add the word list, thesaurus, indicators, abbreviations and
  clue type descriptions.
  - Done when: each lookup is tested, for example "sailor" gives AB and TAR.

### Phase 2: Solving

- [x] **4. Models.** Create an Ollama or Hugging Face model from the
  configured list, with clear errors for a missing key, a model that is not
  downloaded or a service that is not running.
  - Done when: a `live` test gets a reply and a tool call from one model of
    each kind.
- [x] **5. Single-agent solver.** *Learning: tool-calling agents, graph
  workflows.* One agent proposes a solution using the tools. Python verifies
  it, and failures go back to the agent with the reason. Limit attempts and
  model calls.
  - Done when: tests with a fake model cover success, retry and giving up,
    and a `live` run solves a clue.
- [x] **6. Baseline evaluation.** *Learning: evaluation.* A script that scores
  accuracy, clue type, confidence and time for each model. Extend the clue set
  with harder clues, multi-word answers and known letters.
  - Done when: baseline results are recorded, the default local model is
    chosen and an accuracy target is agreed.
  - Agreed: the default local model is `gpt-oss-20b`. The target is at least
    90% of answers correct on the full clue set, and at least 95% of
    high-confidence answers correct. Results are in
    [evaluation/README.md](evaluation/README.md).
- [x] **6a. Command line and debugging.** A command that solves one clue and
  prints the full result, and a VS Code configuration to step through it.
  - Done when: the command solves a clue, the debugger pauses at breakpoints
    in the solver, and tests cover valid input, invalid input and an
    unavailable model.

### Phase 3: A usable app

- [ ] **7. Sessions and API.** Start a solve, follow its progress, cancel it,
  reveal the next hint and update known letters. Apply the time limit. Updating
  known letters solves the clue again only if the current answer no longer fits.
  - Done when: tests show that sessions are separate, cancelling and timing
    out stop the work, and no response contains unrevealed hints.
- [ ] **8. Web pages.** The main page has the clue form, model choice, time
  limit, progress, cancel button, hints and low-confidence warning. Two more
  pages explain the clue types with examples and show the cryptic reference
  lists, both using the data from step 3.
  - Done when: a clue can be taken from entry to answer in the browser, and
    the pages work with a keyboard and on a phone-sized screen.

### Phase 4: Chat and specialists

- [ ] **9. Chat and tracing.** *Learning: memory, evaluation.* Add the tutor
  with saved conversations and the answer protections above, and turn on
  tracing. Agree the tracing tool first.
  - Done when: the tutor remembers earlier messages, and tests that try to
    trick it do not reveal the answer.
- [ ] **10. Specialist agents.** *Learning: multiple agents.* A supervisor
  picks specialists by likely clue type. Build it directly in LangGraph to
  learn how it works. Keep the single agent available.
  - Done when: both versions have been scored on the same clues, and the
    default is chosen on accuracy, time and cost.

### Phase 5: Finish

- [ ] **11. Hint quality.** Check hints automatically for leaked answers, then
  review a sample by hand for correctness and usefulness. Improve prompts
  where needed.
  - Done when: there are no leaks and the review results are recorded.
- [ ] **12. Documentation.** Update the README with setup, running, choosing
  models and evaluation. Check every success criterion in the scope.
  - Done when: someone can run the app by following the README alone.

## Risks

| Risk | Response |
| --- | --- |
| Costs for the remote models go over budget | Use a local model for development |
| Local models are too slow on this laptop | Show progress, allow cancelling |
| Models solve too few clues | Step 6 shows this before the web app is built; adjust prompts, tools or models |
| A wrong solution passes verification | Require the length, letters and wordplay to agree, and show confidence |
| Hosted models or prices change | Keep the model list in configuration |
| Reference data cannot be shared | Check licences in step 3, before relying on the data |

## Decisions needed

- **Step 9:** hosted or local tracing.
