"""Score models on clues with known answers.

Run from the project folder, for example:
    uv run python -m evaluation.score --model gpt-oss-20b --limit 5
"""

import argparse
import asyncio
import json
import statistics
import time
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from cryptic_clue_solver.config import ModelOption, Settings, load_catalogue
from cryptic_clue_solver.llm import ModelUnavailableError
from cryptic_clue_solver.models import (
    Clue,
    ClueType,
    Confidence,
    SolveResult,
)
from cryptic_clue_solver.solver.graph import solve
from cryptic_clue_solver.tools.letters import letters_only

CLUES_FILE = Path("tests/clues.json")
RESULTS_FOLDER = Path("evaluation/results")


class KnownClue(BaseModel):
    """A clue with its known answer and type."""

    clue: Clue
    answer: str
    clue_type: ClueType


class Score(BaseModel):
    """How a model did on one clue."""

    clue: str
    expected: str
    expected_type: ClueType
    seconds: float
    result: SolveResult | None = None
    error: str | None = None

    @property
    def correct(self) -> bool:
        """Whether the answer is right."""
        solution = self.result and self.result.solution
        return bool(solution) and letters_only(
            solution.answer
        ) == letters_only(self.expected)

    @property
    def type_correct(self) -> bool:
        """Whether the clue type is right."""
        solution = self.result and self.result.solution
        return bool(solution) and solution.clue_type == self.expected_type


def load_clues(path: Path = CLUES_FILE) -> list[KnownClue]:
    """Read the clues with known answers.

    Args:
        path: The JSON file to read.

    Returns:
        The clues, in the order they are listed.
    """
    records = json.loads(path.read_text(encoding="utf-8"))["clues"]
    return [
        KnownClue(
            clue=Clue(
                text=record["clue"],
                enumeration=record["enumeration"],
                known_letters=record["known_letters"],
            ),
            answer=record["answer"],
            clue_type=record["type"],
        )
        for record in records
    ]


async def score_clue(
    known: KnownClue,
    option: ModelOption,
    settings: Settings,
    time_limit: float,
) -> Score:
    """Solve one clue and compare it with the known answer.

    Args:
        known: The clue and its answer.
        option: The model to use.
        settings: Solver limits and connection details.
        time_limit: Seconds allowed.

    Returns:
        The score. Running out of time is recorded as an error.

    Raises:
        ModelUnavailableError: If the model cannot be used at all.
    """
    start = time.perf_counter()
    result, error = None, None
    try:
        async with asyncio.timeout(time_limit):
            result = await solve(known.clue, option, settings)
    except TimeoutError:
        error = f"No answer within {time_limit:.0f} seconds"
    return Score(
        clue=str(known.clue),
        expected=known.answer,
        expected_type=known.clue_type,
        seconds=time.perf_counter() - start,
        result=result,
        error=error,
    )


def describe(score: Score) -> str:
    """Return a one-line description of a score."""
    if score.result is None:
        return f"FAIL {score.expected}: {score.error}"
    result = score.result
    solution = result.solution
    given = (
        f"{solution.answer} ({solution.clue_type})" if solution else "none"
    )
    return (
        f"{'OK  ' if score.correct else 'MISS'} {score.expected}: {given}, "
        f"{result.status}, {result.confidence} confidence, "
        f"{result.attempts} attempts, {result.model_calls} calls, "
        f"{score.seconds:.0f}s"
    )


def summarise(name: str, scores: Sequence[Score]) -> str:
    """Return a Markdown summary of a model's scores.

    Args:
        name: The model's name.
        scores: Its scores. There must be at least one.
    """
    total = len(scores)
    seconds = [score.seconds for score in scores]
    lines = [
        f"### {name}",
        "",
        f"- Correct answers: {sum(s.correct for s in scores)}/{total}",
        f"- Correct clue types: {sum(s.type_correct for s in scores)}/{total}",
        f"- Time per clue: {statistics.median(seconds):.0f}s typical, "
        f"{max(seconds):.0f}s longest",
    ]
    for level in reversed(Confidence):
        group = [
            s for s in scores if s.result and s.result.confidence == level
        ]
        if group:
            right = sum(s.correct for s in group)
            lines.append(f"- {level.capitalize()} confidence: "
                         f"{right}/{len(group)} correct")
    return "\n".join(lines)


async def score_model(
    option: ModelOption,
    clues: Sequence[KnownClue],
    settings: Settings,
    time_limit: float,
    at_once: int,
) -> list[Score]:
    """Score one model on every clue, printing progress.

    Args:
        option: The model to score.
        clues: The clues to solve.
        settings: Solver limits and connection details.
        time_limit: Seconds allowed for each clue.
        at_once: Clues to solve at the same time. Local models always use
            one, because running several would only slow each other down.

    Returns:
        A score for each clue.
    """
    slots = asyncio.Semaphore(at_once if option.provider != "ollama" else 1)

    async def run(known: KnownClue) -> Score:
        """Wait for a free slot and score a clue."""
        async with slots:
            score = await score_clue(known, option, settings, time_limit)
        print(describe(score), flush=True)
        return score

    return await asyncio.gather(*map(run, clues))


def save(option: ModelOption, scores: Sequence[Score]) -> Path:
    """Write the full scores to a dated JSON file.

    Args:
        option: The model that was scored.
        scores: Its scores.

    Returns:
        The file written.
    """
    RESULTS_FOLDER.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    path = RESULTS_FOLDER / f"{stamp}-{option.id}.json"
    content = {
        "model": option.model_dump(),
        "scores": [
            score.model_dump(mode="json") | {"correct": score.correct}
            for score in scores
        ],
    }
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")
    return path


def parse_arguments(arguments: Sequence[str] | None) -> argparse.Namespace:
    """Read the command line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", action="append", help="model id; repeat for several"
    )
    parser.add_argument("--skip", type=int, default=0, help="clues to skip")
    parser.add_argument("--limit", type=int, help="most clues to use")
    parser.add_argument("--time-limit", type=float, default=600)
    parser.add_argument(
        "--at-once", type=int, default=6, help="remote clues at one time"
    )
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    """Score each chosen model in turn."""
    options = parse_arguments(arguments)
    clues = load_clues()[options.skip :][: options.limit]
    if not clues:
        raise SystemExit("No clues selected.")
    catalogue = load_catalogue()
    for model_id in options.model or [catalogue.default]:
        option = catalogue.get(model_id)
        try:
            scores = asyncio.run(
                score_model(
                    option,
                    clues,
                    Settings(),
                    options.time_limit,
                    options.at_once,
                )
            )
        except ModelUnavailableError as error:
            print(error)
            continue
        print(f"\n{summarise(option.label, scores)}")
        print(f"\nSaved to {save(option, scores)}\n")


if __name__ == "__main__":
    main()
