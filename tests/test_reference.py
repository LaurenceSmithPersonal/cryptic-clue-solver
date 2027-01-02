"""Tests for the cryptic reference lists."""

import pytest

from cryptic_clue_solver.models import ClueType
from cryptic_clue_solver.tools import reference
from cryptic_clue_solver.tools.letters import check_wordplay


def test_abbreviations() -> None:
    """Common abbreviations are found whatever the case."""
    assert {"AB", "TAR"} <= set(reference.abbreviations_for("Sailor"))
    assert reference.abbreviations_for("zebra") == []


def test_indicators() -> None:
    """A phrase can indicate more than one clue type."""
    assert reference.clue_types_for("Broken") == [ClueType.ANAGRAM]
    assert set(reference.clue_types_for("upset")) == {
        ClueType.ANAGRAM,
        ClueType.REVERSAL,
    }
    assert reference.clue_types_for("zebra") == []


def test_disposition_indicates_an_anagram() -> None:
    """The word is found with or without "of"."""
    for phrase in ("Disposition", "disposition of"):
        assert ClueType.ANAGRAM in reference.clue_types_for(phrase)


def test_entries_can_be_looked_up() -> None:
    """Every entry is stored in the form that lookups use."""
    for phrase, short_forms in reference.all_abbreviations().items():
        assert reference.abbreviations_for(phrase) == short_forms
    for clue_type, phrases in reference.all_indicators().items():
        for phrase in phrases:
            assert clue_type in reference.clue_types_for(phrase)


def test_every_clue_type_has_a_guide() -> None:
    """The guides cover each type once."""
    types = [guide.type for guide in reference.clue_type_guides()]
    assert sorted(types) == sorted(ClueType)


@pytest.mark.parametrize(
    "guide", reference.clue_type_guides(), ids=lambda guide: guide.type
)
def test_guide_examples_are_correct(
    guide: reference.ClueTypeGuide,
) -> None:
    """Examples pass the letter checks and quote the clue exactly."""
    example = guide.example
    result = check_wordplay(guide.type, example.parts, example.answer)
    assert result is not False
    for quoted in (example.definition, *example.indicators):
        assert quoted in example.clue
    assert len(example.answer) == int(example.enumeration)
