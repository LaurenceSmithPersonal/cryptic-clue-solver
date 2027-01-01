"""Tests for the word list."""

import pytest

from cryptic_clue_solver.tools.words import WordList


@pytest.fixture
def word_list() -> WordList:
    """Return a small word list."""
    return WordList(["heart", "earth", "Hater", "ice cream", "ache"])


def test_matching(word_list: WordList) -> None:
    """Words are found from known letters."""
    assert word_list.matching("_EA__") == ["heart"]
    assert word_list.matching("I_______") == ["ice cream"]
    assert word_list.matching("Z____") == []


def test_anagrams(word_list: WordList) -> None:
    """Anagrams are found, leaving out the original word."""
    assert word_list.anagrams("heart") == ["earth", "Hater"]


def test_contains(word_list: WordList) -> None:
    """Case and spacing do not matter."""
    assert "ICECREAM" in word_list
    assert "zebra" not in word_list


def test_supplied_list_has_test_answers(clue_records: list[dict]) -> None:
    """The real list includes phrases and every test answer."""
    supplied = WordList.load()
    missing = [
        record["answer"]
        for record in clue_records
        if record["answer"] not in supplied
    ]
    assert missing == []
