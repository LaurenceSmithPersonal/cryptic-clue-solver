"""Tests for the letter checks."""

from typing import Any

import pytest

from cryptic_clue_solver.tools import letters

UNCHECKABLE = {"homophone", "double definition"}


def test_every_checkable_clue_passes(
    clue_records: list[dict[str, Any]],
) -> None:
    """The checks confirm the known solutions."""
    for record in clue_records:
        expected = None if record["type"] in UNCHECKABLE else True
        result = letters.check_wordplay(
            record["type"], record["parts"], record["answer"]
        )
        assert result is expected, record["clue"]


def test_every_wrong_answer_fails(
    clue_records: list[dict[str, Any]],
) -> None:
    """The checks reject the answers to other clues."""
    for record in clue_records:
        if record["type"] in UNCHECKABLE:
            continue
        for other in clue_records:
            if other["answer"] != record["answer"]:
                assert not letters.check_wordplay(
                    record["type"], record["parts"], other["answer"]
                ), (record["clue"], other["answer"])


def test_letters_only() -> None:
    """Spaces, punctuation, case and accents are ignored."""
    assert letters.letters_only("Crème-brûlée 2!") == "CREMEBRULEE"


@pytest.mark.parametrize(
    ("answer", "pattern", "fits"),
    [
        ("top hat", "T____T", True),
        ("ache", "A__D", False),
        ("ache", "A____", False),
    ],
)
def test_matches_pattern(answer: str, pattern: str, fits: bool) -> None:
    """Length and known letters must both agree."""
    assert letters.matches_pattern(answer, pattern) is fits


def test_unchanged_text_is_not_wordplay() -> None:
    """Repeating the answer is not an anagram, hidden word or deletion."""
    assert not letters.is_anagram("heart", "heart")
    assert not letters.is_hidden("ache", "ache")
    assert not letters.is_deletion("late", "late")


@pytest.mark.parametrize(
    "answer", ["late", "plat", "lat", "plte"]
)
def test_deletion_positions(answer: str) -> None:
    """Letters can be removed from either end, both ends or the middle."""
    assert letters.is_deletion("plate", answer)


def test_letter_differences() -> None:
    """Unused and extra letters are both found."""
    assert letters.letter_differences("our mad carer", "ARMORED CAR") == (
        "U",
        "",
    )
    assert letters.letter_differences("heart", "earths") == ("", "S")


def test_container_needs_two_parts() -> None:
    """A container with the wrong number of parts fails."""
    assert not letters.check_wordplay("container", ["CAT"], "COAT")


def test_container_parts_are_in_order() -> None:
    """Putting the outer part inside the inner part fails."""
    assert not letters.is_container("O", "CAT", "COAT")
    assert not letters.is_container("CAT", "O", "OCAT")


def test_empty_parts_fail() -> None:
    """No check passes without any letters to work on."""
    for clue_type in ("anagram", "hidden", "reversal", "container",
                      "charade", "deletion", "acrostic"):
        assert not letters.check_wordplay(clue_type, [], "ACHE")
