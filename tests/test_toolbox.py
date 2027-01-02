"""Tests for the tools given to the solving agent."""

from cryptic_clue_solver.solver import toolbox
from cryptic_clue_solver.tools.letters import letters_only


def test_check_wordplay() -> None:
    """The result is described in words."""
    request = {"clue_type": "container", "parts": ["CAT", "O"]}
    check = toolbox.check_wordplay.invoke
    assert check(request | {"answer": "COAT"}) == "Correct."
    assert check(request | {"answer": "TACO"}).startswith("Wrong")
    assert "cannot be checked" in check(
        {"clue_type": "homophone", "parts": ["PAIR"], "answer": "PEAR"}
    )


def test_wrong_anagram_is_explained() -> None:
    """A misspelled anagram gets the letters at fault and the real one."""
    result = toolbox.check_wordplay.invoke(
        {
            "clue_type": "anagram",
            "parts": ["our mad carer"],
            "answer": "ARMORED CAR",
        }
    )
    assert result.startswith("Wrong")
    assert "Unused letters: U. Extra letters: none." in result
    assert "armoured car" in result


def test_find_anagrams() -> None:
    """Anagrams come from the real word list."""
    result = toolbox.find_anagrams.invoke({"text": "heart"})
    assert "earth" in result.lower()
    assert "Copy the spelling" in result
    assert toolbox.find_anagrams.invoke({"text": "zzz"}) == "Nothing found."


def test_find_words_limits_results() -> None:
    """Long lists are shortened and say so."""
    result = toolbox.find_words.invoke({"pattern": "A____"})
    assert result.count(",") == toolbox.MAX_RESULTS - 1
    assert "more)" in result


def test_find_synonyms_by_length() -> None:
    """Synonyms can be limited to one length."""
    result = toolbox.find_synonyms.invoke({"phrase": "goal", "length": 6})
    words = result.split(", ")
    assert "target" in words
    assert all(len(letters_only(word)) == 6 for word in words)


def test_look_up_cryptic_meaning() -> None:
    """Both short forms and indicators are returned."""
    look_up = toolbox.look_up_cryptic_meaning.invoke
    assert "TAR" in look_up({"phrase": "sailor"})
    assert "anagram" in look_up({"phrase": "broken"})
