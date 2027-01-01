"""Tests for the shared data types."""

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from cryptic_clue_solver.models import Clue, Solution


@pytest.mark.parametrize(
    ("line", "text", "lengths"),
    [
        ("Pain felt by some teachers (4)", "Pain felt by some teachers", (4,)),
        ("Frozen dessert (3, 5)", "Frozen dessert", (3, 5)),
        ("Not (quite) finished (2-4)", "Not (quite) finished", (2, 4)),
    ],
)
def test_parse(line: str, text: str, lengths: tuple[int, ...]) -> None:
    """A printed clue is split into its text and word lengths."""
    clue = Clue.parse(line)
    assert (clue.text, clue.word_lengths) == (text, lengths)
    assert clue.length == sum(lengths)


@pytest.mark.parametrize(
    ("known", "expected"),
    [("a__e", "A__E"), ("A??.", "A___"), ("A_-_E", "A__E")],
)
def test_known_letters(known: str, expected: str) -> None:
    """Common ways of writing known letters are accepted."""
    assert Clue.parse("Pain (4)", known).pattern == expected


@pytest.mark.parametrize("known", [None, "", "____"])
def test_no_known_letters(known: str | None) -> None:
    """The pattern is all gaps when nothing is known."""
    clue = Clue.parse("Pain (4)", known)
    assert clue.known_letters is None
    assert clue.pattern == "____"


def test_str_includes_length() -> None:
    """A clue prints with its letter count."""
    assert str(Clue.parse("Frozen dessert (3, 5)")) == "Frozen dessert (3,5)"


@pytest.mark.parametrize(
    ("line", "known"),
    [
        ("No letter count", None),
        ("Bad count (four)", None),
        ("Zero (0)", None),
        ("(4)", None),
        ("Pain (4)", "A_"),
        ("Pain (4)", "A1_E"),
    ],
)
def test_invalid_clues(line: str, known: str | None) -> None:
    """Invalid input is rejected."""
    with pytest.raises((ValueError, ValidationError)):
        Clue.parse(line, known)


def test_plain_text_indicators_are_accepted(
    make_solution: Callable[..., Solution],
) -> None:
    """An indicator without a meaning is given a general one."""
    solution = make_solution("CRAB", indicators=["collecting"])
    assert solution.indicators[0].text == "collecting"
    assert "container" in solution.indicators[0].meaning
