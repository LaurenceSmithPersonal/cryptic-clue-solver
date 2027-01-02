"""Data types shared across the application."""

import re
from enum import StrEnum
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

_CLUE_WITH_LENGTH = re.compile(r"^(?P<text>.+?)\s*\((?P<length>[^()]*)\)$")
_LENGTH = re.compile(r"\d+(?:\s*[,-]\s*\d+)*")


class ClueType(StrEnum):
    """The main kinds of cryptic clue."""

    ANAGRAM = "anagram"
    HIDDEN = "hidden"
    REVERSAL = "reversal"
    CONTAINER = "container"
    CHARADE = "charade"
    DOUBLE_DEFINITION = "double definition"
    HOMOPHONE = "homophone"
    DELETION = "deletion"
    ACROSTIC = "acrostic"


class Confidence(StrEnum):
    """How likely a solution is to be right."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Clue(BaseModel):
    """A cryptic clue as entered by the user.

    Attributes:
        text: The clue without its letter count.
        enumeration: Letter count as printed, such as "3,5" or "2-4".
        known_letters: Answer pattern with "_" for each unknown letter, or
            None if no letters are known.
    """

    model_config = ConfigDict(frozen=True)

    text: str = Field(min_length=1)
    enumeration: str
    known_letters: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _tidy(cls, values: dict[str, str | None]) -> dict[str, str | None]:
        """Remove spacing and accept common marks for unknown letters."""
        tidied = dict(values)
        tidied["text"] = (values.get("text") or "").strip()
        tidied["enumeration"] = re.sub(
            r"\s", "", values.get("enumeration") or ""
        )
        # Separators between words carry no information about letters.
        pattern = re.sub(r"[\s,/-]", "", values.get("known_letters") or "")
        pattern = re.sub(r"[?.*]", "_", pattern).upper()
        tidied["known_letters"] = pattern if pattern.strip("_") else None
        return tidied

    @model_validator(mode="after")
    def _check(self) -> Self:
        """Check that the letter count and known letters make sense."""
        if not _LENGTH.fullmatch(self.enumeration) or 0 in self.word_lengths:
            raise ValueError(
                "The letter count should look like 5, 3,5 or 2-4"
            )
        if self.known_letters is None:
            return self
        if not re.fullmatch("[A-Z_]+", self.known_letters):
            raise ValueError(
                "Known letters should be letters, with _ for each gap"
            )
        if len(self.known_letters) != self.length:
            raise ValueError(
                f"Known letters cover {len(self.known_letters)} squares, "
                f"but the answer has {self.length}"
            )
        return self

    @classmethod
    def parse(cls, line: str, known_letters: str | None = None) -> Self:
        """Create a clue from one line ending in its letter count.

        Args:
            line: The clue, such as "Pain felt by some teachers (4)".
            known_letters: Optional pattern, such as "A__E".

        Returns:
            The clue.

        Raises:
            ValueError: If the letter count is missing or anything is invalid.
        """
        match = _CLUE_WITH_LENGTH.match(line.strip())
        if match is None:
            raise ValueError(
                "Add the letter count in brackets at the end, such as (3,5)"
            )
        return cls(
            text=match["text"],
            enumeration=match["length"],
            known_letters=known_letters,
        )

    @property
    def word_lengths(self) -> tuple[int, ...]:
        """Length of each word in the answer."""
        return tuple(
            int(part) for part in re.findall(r"\d+", self.enumeration)
        )

    @property
    def length(self) -> int:
        """Total number of letters in the answer."""
        return sum(self.word_lengths)

    @property
    def pattern(self) -> str:
        """Known letters, or all gaps if none are known."""
        return self.known_letters or "_" * self.length

    def __str__(self) -> str:
        """Return the clue as it would be printed."""
        return f"{self.text} ({self.enumeration})"


class Indicator(BaseModel):
    """Words in a clue that signal how the wordplay works."""

    text: str = Field(description="The exact words from the clue")
    meaning: str = Field(description="What they tell the solver to do")


class Solution(BaseModel):
    """A solved clue, with a field for each hint."""

    answer: str = Field(description="The answer")
    clue_type: ClueType = Field(
        description="The main wordplay. If several are combined, choose the "
        "last operation that produces the answer."
    )
    definition: str = Field(
        description="The exact words from the start or end of the clue that "
        "define the answer"
    )
    indicators: list[Indicator] = Field(
        default_factory=list,
        description="Words that signal the wordplay. May be empty. Never "
        "include words whose letters are used in an anagram.",
    )
    parts: list[str] = Field(
        description="The text the wordplay works on. anagram, hidden and "
        "acrostic: the exact clue words. reversal, deletion and homophone: "
        "the one source word. container: outer then inner. charade: each "
        "piece in order. double definition: the second definition."
    )
    wordplay: str = Field(
        description="A full explanation of how the clue gives the answer"
    )
    certainty: Confidence = Field(description="How sure you are")

    @model_validator(mode="before")
    @classmethod
    def _expand_indicators(cls, values: dict[str, Any]) -> dict[str, Any]:
        """Accept indicators given as plain text.

        Smaller models often leave out the meaning. Rejecting that costs a
        slow retry, in which they tend to drop the indicator altogether.
        """
        indicators = values.get("indicators")
        if not isinstance(indicators, list):
            return values
        meaning = f"signals the {values.get('clue_type')} wordplay"
        return values | {
            "indicators": [
                {"text": item, "meaning": meaning}
                if isinstance(item, str)
                else item
                for item in indicators
            ]
        }


class SolveResult(BaseModel):
    """What the solver produced for a clue.

    Attributes:
        status: "solved" if a solution passed every check, "unverified" if
            the best one failed a check, or "failed" if there is none.
        solution: The best solution found, if any.
        confidence: How likely the solution is to be right.
        problems: Checks that the solution failed.
        attempts: Number of solutions submitted.
        model_calls: Number of model requests made.
    """

    status: Literal["solved", "unverified", "failed"]
    solution: Solution | None = None
    confidence: Confidence = Confidence.LOW
    problems: list[str] = Field(default_factory=list)
    attempts: int = 0
    model_calls: int = 0
