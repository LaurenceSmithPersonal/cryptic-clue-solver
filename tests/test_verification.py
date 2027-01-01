"""Tests for checking proposed solutions."""

from collections.abc import Callable
from typing import Any

import pytest

from cryptic_clue_solver.models import Clue, Confidence, Solution
from cryptic_clue_solver.solver.verification import verify

MakeClue = Callable[[str], Clue]
MakeSolution = Callable[..., Solution]


def test_known_solutions_pass(
    clue_records: list[dict[str, Any]],
    make_clue: MakeClue,
    make_solution: MakeSolution,
) -> None:
    """Every known solution is accepted."""
    for record in clue_records:
        answer = record["answer"]
        report = verify(make_clue(answer), make_solution(answer))
        assert report.problems == [], answer


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"answer": "EARTHS"}, "has 6 letters"),
        ({"answer": "HEART"}, "already printed"),
        ({"definition": "heart"}, "start or end"),
        ({"definition": ""}, "start or end"),
        (
            {"indicators": [{"text": "smashed", "meaning": "anagram"}]},
            "'smashed' is not in the clue",
        ),
        ({"wordplay": " "}, "explanation is missing"),
        ({"parts": ["broken"]}, "do not give EARTH"),
        ({"parts": ["hater"]}, "'hater' is not in the clue"),
    ],
)
def test_problems_are_reported(
    changes: dict[str, Any],
    problem: str,
    make_clue: MakeClue,
    make_solution: MakeSolution,
) -> None:
    """Each kind of mistake is described."""
    report = verify(make_clue("EARTH"), make_solution("EARTH", **changes))
    assert any(problem in text for text in report.problems)
    assert report.confidence == Confidence.LOW


def test_known_letters_must_fit(make_solution: MakeSolution) -> None:
    """An answer that clashes with the grid is rejected."""
    clue = Clue.parse("Broken heart on our planet (5)", "S____")
    assert "known letters" in verify(clue, make_solution("EARTH")).problems[0]


@pytest.mark.parametrize(
    ("answer", "changes", "expected"),
    [
        ("EARTH", {}, Confidence.HIGH),
        ("EARTH", {"certainty": "low"}, Confidence.LOW),
        # Only the definition can be checked for these types.
        ("SPRING", {}, Confidence.MEDIUM),
        ("BYE", {}, Confidence.MEDIUM),
        # Parts that join correctly but do not come from the clue.
        ("CRAB", {"clue_type": "charade", "parts": ["CR", "AB"]},
         Confidence.MEDIUM),
    ],
)
def test_confidence(
    answer: str,
    changes: dict[str, Any],
    expected: Confidence,
    make_clue: MakeClue,
    make_solution: MakeSolution,
) -> None:
    """Confidence reflects how much of a solution was confirmed."""
    report = verify(make_clue(answer), make_solution(answer, **changes))
    assert report.problems == []
    assert report.confidence == expected
