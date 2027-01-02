"""Build the hints for a solved clue.

The first four hints are worded here and only ever quote the clue itself. The
model's own explanations often contain the answer, so they are kept for the
last hint.
"""

import re

from pydantic import BaseModel

from cryptic_clue_solver.models import Clue, ClueType, Solution
from cryptic_clue_solver.solver.verification import find_source
from cryptic_clue_solver.tools.letters import is_anagram, letters_only
from cryptic_clue_solver.tools.reference import (
    clue_type_guides,
    clue_types_for,
)

HINT_TITLES = ("Clue type", "Definition", "Indicators", "Wordplay", "Answer")

_SIGNALS = {
    ClueType.ANAGRAM: "signals that letters are rearranged",
    ClueType.HIDDEN: "signals that the answer is hidden in the clue",
    ClueType.REVERSAL: "signals that something is written backwards",
    ClueType.CONTAINER: "signals that one part goes inside another",
    ClueType.CHARADE: "joins parts of the wordplay together",
    ClueType.DOUBLE_DEFINITION: "links the two definitions",
    ClueType.HOMOPHONE: "signals that something is said aloud",
    ClueType.DELETION: "signals that letters are removed",
    ClueType.ACROSTIC: "signals that first letters are used",
}


class Hint(BaseModel):
    """One hint, as shown to the user."""

    title: str
    text: str


def _count(letters: int) -> str:
    """Return a number of letters in words."""
    return f"{letters} letter{'' if letters == 1 else 's'}"


def _sentence(text: str) -> str:
    """Add a capital letter and a full stop."""
    return f"{text[0].upper()}{text[1:]}."


def _as_printed(text: str, clue: Clue) -> str | None:
    """Return some words as the clue prints them, or None if absent.

    Models change capitals and punctuation, or run words together.
    """
    letters = letters_only(text)
    if not letters:
        return None
    pattern = rf"\b{'[^A-Z]*'.join(letters)}\b"
    found = re.search(pattern, clue.text, re.IGNORECASE)
    return found[0] if found else None


def _wordplay_text(clue: Clue, solution: Solution) -> str:
    """Return the clue without its definition."""
    words = solution.definition.strip()
    text = clue.text.strip()
    if words and text.lower().startswith(words.lower()):
        return text[len(words) :]
    if words and text.lower().endswith(words.lower()):
        return text[: -len(words)]
    return text


def _describe_part(part: str, clue: Clue, solution: Solution) -> str:
    """Say where a part comes from and its length, but not what it is."""
    size = _count(len(letters_only(part)))
    text = _wordplay_text(clue, solution)
    source = find_source(part, text)
    if source:
        return f"“{source}” gives {size}"
    words = text.split()
    for start in range(len(words)):
        for end in range(start + 1, len(words) + 1):
            phrase = " ".join(words[start:end])
            if is_anagram(phrase, part):
                return f"rearranging “{phrase.strip(' ,.;:!?')}” gives {size}"
    return f"another part of the clue gives {size}"


def _quote_parts(clue: Clue, solution: Solution) -> str | None:
    """Quote the parts, if they are all words printed in the clue."""
    printed = [_as_printed(part, clue) for part in solution.parts]
    answer = letters_only(solution.answer)
    if not printed or any(
        text is None or letters_only(text) == answer for text in printed
    ):
        return None
    return f"“{' '.join(filter(None, printed))}”"


def _type_hint(solution: Solution) -> str:
    """Name and describe the clue type."""
    guide = next(
        g for g in clue_type_guides() if g.type == solution.clue_type
    )
    return f"{guide.name}. {guide.description}"


def _definition_hint(clue: Clue, solution: Solution) -> str:
    """Quote the definition."""
    definition = _as_printed(solution.definition, clue)
    if definition is None:
        return (
            "The definition is at the start or end of the clue, but it could "
            "not be pinned down."
        )
    return f"The definition is “{definition}”."


def _indicator_hint(clue: Clue, solution: Solution) -> str:
    """Quote each indicator and say what it signals."""
    lines = []
    for indicator in solution.indicators:
        printed = _as_printed(indicator.text, clue)
        if printed is None:
            continue
        usual = clue_types_for(indicator.text)
        # Models sometimes list the words that supply a part as indicators.
        if not usual and any(
            find_source(part, printed) for part in solution.parts
        ):
            continue
        # In a mixed clue, an indicator may belong to an earlier step.
        kind = (
            solution.clue_type
            if not usual or solution.clue_type in usual
            else usual[0]
        )
        lines.append(f"“{printed}” {_SIGNALS[kind]}.")
    return "\n".join(lines) or "This clue has no separate indicator words."


def _single_source_hint(
    clue: Clue, solution: Solution, instruction: str
) -> str:
    """Describe wordplay that changes one word."""
    described = _describe_part(" ".join(solution.parts), clue, solution)
    return f"{_sentence(described)} {instruction}"


def _container_hint(clue: Clue, solution: Solution) -> str:
    """Describe one part going inside another."""
    if len(solution.parts) != 2:
        return "Put one part of the wordplay inside another."
    outer, inner = (
        _describe_part(part, clue, solution) for part in solution.parts
    )
    return (
        f"The outside: {outer}.\nThe inside: {inner}.\n"
        "Put the second inside the first."
    )


def _wordplay_hint(clue: Clue, solution: Solution) -> str:
    """Explain how the parts fit together without giving the answer."""
    quoted = _quote_parts(clue, solution)
    match solution.clue_type:
        case ClueType.ANAGRAM:
            source = quoted or "the words beside the indicator"
            return f"Rearrange the letters of {source}."
        case ClueType.HIDDEN:
            source = quoted or "the clue"
            return f"Read through {source}: the answer is there, in order."
        case ClueType.ACROSTIC:
            source = quoted or "several words in a row"
            return f"Take the first letter of each word in {source}."
        case ClueType.DOUBLE_DEFINITION:
            source = quoted or "The rest of the clue"
            return f"{source} is a second definition of the same answer."
        case ClueType.REVERSAL:
            return _single_source_hint(clue, solution, "Write it backwards.")
        case ClueType.HOMOPHONE:
            return _single_source_hint(
                clue, solution, "Say it aloud: the answer sounds the same."
            )
        case ClueType.DELETION:
            source = letters_only(" ".join(solution.parts))
            removed = len(source) - len(letters_only(solution.answer))
            return _single_source_hint(
                clue, solution, f"Remove {_count(max(removed, 1))} from it."
            )
        case ClueType.CONTAINER:
            return _container_hint(clue, solution)
    steps = [_describe_part(p, clue, solution) for p in solution.parts]
    return "\n".join(["Join these in order:", *map(_sentence, steps)])


def build_hints(clue: Clue, solution: Solution) -> list[Hint]:
    """Build every hint, from weakest to strongest.

    Args:
        clue: The clue that was solved.
        solution: Its solution.

    Returns:
        One hint for each title. Only the last contains the answer.
    """
    texts = (
        _type_hint(solution),
        _definition_hint(clue, solution),
        _indicator_hint(clue, solution),
        _wordplay_hint(clue, solution),
        f"{solution.answer.upper()}\n{solution.wordplay}",
    )
    return [
        Hint(title=title, text=text)
        for title, text in zip(HINT_TITLES, texts, strict=True)
    ]
