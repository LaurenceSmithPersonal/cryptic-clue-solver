"""Check proposed solutions without relying on the language model."""

import re
from dataclasses import dataclass, field

from cryptic_clue_solver.models import Clue, ClueType, Confidence, Solution
from cryptic_clue_solver.tools.letters import (
    check_wordplay,
    letters_only,
    matches_pattern,
)
from cryptic_clue_solver.tools.reference import abbreviations_for
from cryptic_clue_solver.tools.thesaurus import (
    related_words,
    supports_definition,
)
from cryptic_clue_solver.tools.words import (
    WordList,
    explain_wrong_anagram,
)

# These work on words that are printed in the clue.
_USES_CLUE_WORDS = {ClueType.ANAGRAM, ClueType.HIDDEN, ClueType.ACROSTIC}

# Every letter of the parts is used, so none is left over for an indicator.
_USES_EVERY_PART_WORD = {ClueType.ANAGRAM, ClueType.ACROSTIC}

_LONGEST_PHRASE = 4


@dataclass
class Report:
    """The result of checking a solution.

    Attributes:
        problems: What is wrong, worded so that the agent can correct it.
        confidence: How likely the solution is to be right.
    """

    problems: list[str] = field(default_factory=list)
    confidence: Confidence = Confidence.LOW


def _phrases(text: str) -> list[str]:
    """Return every run of up to four words in a clue."""
    words = re.findall(r"[\w']+", text)
    return [
        " ".join(words[start : start + size])
        for size in range(1, _LONGEST_PHRASE + 1)
        for start in range(len(words) - size + 1)
    ]


def fit_problems(clue: Clue, answer: str) -> list[str]:
    """Check the answer against the grid and the clue text.

    Args:
        clue: The clue being solved.
        answer: The proposed answer.

    Returns:
        The first thing that is wrong, or an empty list.
    """
    letters = letters_only(answer)
    if len(letters) != clue.length:
        return [
            f"{answer} has {len(letters)} letters, but the answer needs "
            f"{clue.length}."
        ]
    words = [letters_only(word) for word in re.split(r"[\s-]+", answer)]
    if tuple(len(word) for word in words if word) != clue.word_lengths:
        return [
            f"The word breaks in {answer} do not fit ({clue.enumeration})."
        ]
    if not matches_pattern(answer, clue.pattern):
        return [f"{answer} does not fit the known letters {clue.pattern}."]
    if letters in {letters_only(word) for word in _phrases(clue.text)}:
        return [f"{answer} is already printed in the clue."]
    return []


def _quote_problems(clue: Clue, solution: Solution) -> list[str]:
    """Check that the definition and indicators are quoted from the clue."""
    text = letters_only(clue.text)
    definition = letters_only(solution.definition)
    problems = []
    if not definition or not (
        text.startswith(definition) or text.endswith(definition)
    ):
        problems.append(
            f"The definition '{solution.definition}' must be the exact words "
            "at the start or end of the clue."
        )
    problems += [
        f"The indicator '{indicator.text}' is not in the clue."
        for indicator in solution.indicators
        if letters_only(indicator.text) not in text
    ]
    return problems


def _outside_parts(clue: Clue, parts: list[str]) -> list[str]:
    """Return the letters of each stretch of the clue not used by the parts."""
    remaining = clue.text
    for part in parts:
        letters = letters_only(part)
        if letters:
            # Models may run the words of a part together, so allow for gaps.
            pattern = rf"\b{'[^A-Z]*'.join(letters)}\b"
            remaining = re.sub(
                pattern, "|", remaining, count=1, flags=re.IGNORECASE
            )
    return [letters_only(stretch) for stretch in remaining.split("|")]


def _overlap_problems(clue: Clue, solution: Solution) -> list[str]:
    """Check that no indicator is also part of the letters being used."""
    if solution.clue_type not in _USES_EVERY_PART_WORD:
        return []
    text = letters_only(clue.text)
    outside = _outside_parts(clue, solution.parts)
    return [
        f"The indicator '{indicator.text}' overlaps the parts "
        f"{solution.parts}. Choose other words as the indicator."
        for indicator in solution.indicators
        if (letters := letters_only(indicator.text)) in text
        and not any(letters in stretch for stretch in outside)
    ]


def _wordplay_problems(clue: Clue, solution: Solution) -> list[str]:
    """Check that the wordplay is explained and gives the answer."""
    problems = []
    if not solution.wordplay.strip():
        problems.append("The wordplay explanation is missing.")
    result = check_wordplay(
        solution.clue_type, solution.parts, solution.answer
    )
    if result is False:
        problem = (
            f"The parts {solution.parts} do not give {solution.answer} as "
            f"a clue of type '{solution.clue_type}'."
        )
        if solution.clue_type == ClueType.ANAGRAM:
            source = " ".join(solution.parts)
            problem += f" {explain_wrong_anagram(source, solution.answer)}"
        problems.append(problem)
    if solution.clue_type in _USES_CLUE_WORDS:
        text = letters_only(clue.text)
        # Anagrams may include an abbreviation, so short parts are allowed.
        problems += [
            f"'{part}' is not in the clue."
            for part in solution.parts
            if len(letters_only(part)) > 2 and letters_only(part) not in text
        ]
    return problems


def find_source(part: str, text: str) -> str | None:
    """Find the words that a part of the wordplay comes from.

    Args:
        part: A piece of the wordplay, such as "CAR".
        text: The clue, or the section of it to search.

    Returns:
        The words, such as "Vehicle", or None if there is no known link.
    """
    target = letters_only(part)
    return next(
        (
            phrase
            for phrase in _phrases(text)
            if target
            in map(letters_only, (phrase, *abbreviations_for(phrase)))
            or target in map(letters_only, related_words(phrase))
        ),
        None,
    )


def _is_grounded(part: str, clue: Clue) -> bool:
    """Check that a part of the wordplay comes from words in the clue.

    Any answer can be split into made-up parts, so parts that join correctly
    prove little unless each one is linked to the clue.
    """
    target = letters_only(part)
    printed = len(target) > 2 and target in letters_only(clue.text)
    return printed or find_source(part, clue.text) is not None


def _confidence(clue: Clue, solution: Solution) -> Confidence:
    """Judge a solution that passed every check."""
    wordplay = check_wordplay(
        solution.clue_type, solution.parts, solution.answer
    ) is True and all(_is_grounded(part, clue) for part in solution.parts)
    definition = supports_definition(solution.definition, solution.answer)
    if wordplay and definition and solution.answer in WordList.load():
        evidence = Confidence.HIGH
    elif wordplay or definition:
        evidence = Confidence.MEDIUM
    else:
        evidence = Confidence.LOW
    # The model's opinion can lower the result but never raise it.
    order = list(Confidence)
    return min(evidence, solution.certainty, key=order.index)


def verify(clue: Clue, solution: Solution) -> Report:
    """Check a proposed solution against its clue.

    Args:
        clue: The clue being solved.
        solution: The proposed solution.

    Returns:
        The problems found and the resulting confidence.
    """
    problems = [
        *fit_problems(clue, solution.answer),
        *_quote_problems(clue, solution),
        *_overlap_problems(clue, solution),
        *_wordplay_problems(clue, solution),
    ]
    if problems:
        return Report(problems=problems)
    return Report(confidence=_confidence(clue, solution))
