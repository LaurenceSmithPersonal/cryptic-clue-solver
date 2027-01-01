"""Shared test data."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cryptic_clue_solver.models import Clue, Solution


@pytest.fixture(scope="session")
def clue_records() -> list[dict[str, Any]]:
    """Return the clues with known solutions."""
    path = Path(__file__).parent / "clues.json"
    return json.loads(path.read_text(encoding="utf-8"))["clues"]


@pytest.fixture
def make_solution(
    clue_records: list[dict[str, Any]],
) -> Callable[..., Solution]:
    """Return a function giving the known solution to a test clue."""

    def build(known: str, /, **changes: Any) -> Solution:
        record = next(c for c in clue_records if c["answer"] == known)
        values = {
            "answer": known,
            "clue_type": record["type"],
            "definition": record["definition"],
            "indicators": [
                {"text": text, "meaning": "signals the wordplay"}
                for text in record["indicators"]
            ],
            "parts": record["parts"],
            "wordplay": record["wordplay"],
            "certainty": "high",
        }
        return Solution.model_validate(values | changes)

    return build


@pytest.fixture
def make_clue(clue_records: list[dict[str, Any]]) -> Callable[[str], Clue]:
    """Return a function giving the test clue for an answer."""

    def build(answer: str) -> Clue:
        record = next(c for c in clue_records if c["answer"] == answer)
        return Clue(
            text=record["clue"],
            enumeration=record["enumeration"],
            known_letters=record["known_letters"],
        )

    return build
