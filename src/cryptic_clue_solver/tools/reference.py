"""Look up cryptic abbreviations, indicators and clue types."""

import json
import re
from functools import lru_cache
from importlib import resources

from pydantic import BaseModel

from cryptic_clue_solver.models import ClueType


class ClueExample(BaseModel):
    """A worked example of a clue."""

    clue: str
    enumeration: str
    answer: str
    definition: str
    indicators: list[str]
    parts: list[str]
    wordplay: str


class ClueTypeGuide(BaseModel):
    """An explanation of one clue type."""

    type: ClueType
    name: str
    description: str
    how_to_spot: str
    example: ClueExample


def _read(name: str) -> str:
    """Read a file from the package data."""
    folder = resources.files("cryptic_clue_solver") / "data"
    return (folder / name).read_text(encoding="utf-8")


def _tidy(phrase: str) -> str:
    """Put a phrase in the form used by the lists."""
    return " ".join(re.findall(r"[a-z']+", phrase.lower()))


@lru_cache
def all_abbreviations() -> dict[str, list[str]]:
    """Return every clue word with its usual short forms."""
    return json.loads(_read("abbreviations.json"))


@lru_cache
def all_indicators() -> dict[ClueType, list[str]]:
    """Return common indicators for each clue type that has them."""
    return {
        ClueType(name): phrases
        for name, phrases in json.loads(_read("indicators.json")).items()
    }


@lru_cache
def clue_type_guides() -> list[ClueTypeGuide]:
    """Return the explanation of each clue type."""
    return [
        ClueTypeGuide.model_validate(item)
        for item in json.loads(_read("clue_types.json"))
    ]


def abbreviations_for(phrase: str) -> list[str]:
    """Find the short forms a clue word usually stands for.

    Args:
        phrase: Words from a clue, such as "sailor".

    Returns:
        Short forms such as AB and TAR, or an empty list.
    """
    return all_abbreviations().get(_tidy(phrase), [])


def clue_types_for(phrase: str) -> list[ClueType]:
    """Find the clue types that a phrase commonly indicates.

    Args:
        phrase: Words from a clue, such as "broken".

    Returns:
        The matching clue types, or an empty list.
    """
    tidied = _tidy(phrase)
    return [
        clue_type
        for clue_type, phrases in all_indicators().items()
        if tidied in phrases
    ]
