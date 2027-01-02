"""Tests for the hints."""

import re
from collections.abc import Callable
from typing import Any

import pytest

from cryptic_clue_solver.hints import HINT_TITLES, build_hints
from cryptic_clue_solver.models import Clue, Solution
from cryptic_clue_solver.tools.letters import letters_only

MakeClue = Callable[[str], Clue]
MakeSolution = Callable[..., Solution]


def test_only_the_last_hint_gives_the_answer(
    clue_records: list[dict[str, Any]],
    make_clue: MakeClue,
    make_solution: MakeSolution,
) -> None:
    """Earlier hints contain no answer, even if the model wrote it there."""
    for record in clue_records:
        answer = record["answer"]
        clue = make_clue(answer)
        solution = make_solution(
            answer,
            indicators=[
                {"text": text, "meaning": f"gives {answer}"}
                for text in record["indicators"]
            ],
        )
        *early, last = build_hints(clue, solution)
        assert answer in last.text
        for hint in early:
            # Quoting the clue is safe, even when it hides the answer.
            words = re.sub(re.escape(clue.text), "", hint.text)
            for quote in re.findall("“(.+?)”", words):
                assert quote.lower() in clue.text.lower()
                words = words.replace(quote, "")
            assert letters_only(answer) not in letters_only(words), hint


def test_hints_are_in_order(
    make_clue: MakeClue, make_solution: MakeSolution
) -> None:
    """Each hint covers its own subject."""
    hints = build_hints(make_clue("EARTH"), make_solution("EARTH"))
    assert tuple(hint.title for hint in hints) == HINT_TITLES
    texts = [hint.text for hint in hints]
    assert texts[0].startswith("Anagram.")
    assert "“our planet”" in texts[1]
    assert "“Broken” signals that letters are rearranged" in texts[2]
    assert "“heart”" in texts[3]


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("ACHE", "Read through “teachers”"),
        ("REGAL", "“beer” gives 5 letters. Write it backwards."),
        ("MAID", "The inside: “one” gives 1 letter."),
        ("CARPET", "“favourite” gives 3 letters."),
        ("SPRING", "“to jump” is a second definition"),
        ("BYE", "“Purchase” gives 3 letters. Say it aloud"),
        ("LATE", "Remove 1 letter"),
        ("STAR", "each word in “some tribes always reckon”"),
        ("MATES", "Rearranging “team” gives 4 letters."),
    ],
)
def test_wordplay_for_each_type(
    answer: str,
    expected: str,
    make_clue: MakeClue,
    make_solution: MakeSolution,
) -> None:
    """The wordplay is explained using words from the clue."""
    hints = build_hints(make_clue(answer), make_solution(answer))
    assert expected in hints[3].text


def test_quotes_match_the_clue(
    make_clue: MakeClue, make_solution: MakeSolution
) -> None:
    """Words that the model ran together are shown as printed."""
    solution = make_solution("ARMOURED CAR", parts=["OURMADCARER"])
    hints = build_hints(make_clue("ARMOURED CAR"), solution)
    assert "“our mad carer”" in hints[3].text


@pytest.mark.parametrize("clue_type", ["anagram", "container", "hidden"])
def test_unchecked_solution_is_not_quoted(
    clue_type: str, make_clue: MakeClue, make_solution: MakeSolution
) -> None:
    """Text that is not from the clue could be the answer, so is left out."""
    solution = make_solution(
        "EARTH",
        clue_type=clue_type,
        definition="EARTH",
        indicators=[{"text": "EARTH", "meaning": "EARTH"}],
        parts=["EARTH"],
    )
    early = build_hints(make_clue("EARTH"), solution)[:4]
    assert not any("EARTH" in hint.text.upper() for hint in early)


def test_words_that_supply_parts_are_not_indicators(
    make_clue: MakeClue, make_solution: MakeSolution
) -> None:
    """Words that stand for a part are left for the wordplay hint."""
    solution = make_solution(
        "TARGET",
        indicators=[
            {"text": text, "meaning": "joins"} for text in ("Sailor", "obtain")
        ],
    )
    hints = build_hints(make_clue("TARGET"), solution)
    assert hints[2].text == "This clue has no separate indicator words."
