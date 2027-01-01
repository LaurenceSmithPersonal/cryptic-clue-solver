"""Tests for the thesaurus.

These use the installed WordNet data and are skipped without it, because it
is too large to copy into the tests.
"""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest
import wn

from cryptic_clue_solver.tools import thesaurus


@pytest.fixture
def installed() -> None:
    """Skip a test if the WordNet data is missing."""
    try:
        thesaurus._wordnet()
    except thesaurus.ThesaurusMissingError:
        pytest.skip("WordNet data is not installed")


@pytest.fixture
def clear_cache() -> Iterator[None]:
    """Make sure WordNet is opened again before and after a test."""
    thesaurus._wordnet.cache_clear()
    yield
    thesaurus._wordnet.cache_clear()


@pytest.mark.usefixtures("installed")
def test_related_words() -> None:
    """Synonyms are found, including for plurals and leading articles."""
    assert "target" in thesaurus.related_words("goal")
    assert "target" in thesaurus.related_words("the goals")
    assert "goal" not in thesaurus.related_words("goal")
    assert thesaurus.related_words("zzzz") == ()


@pytest.mark.usefixtures("installed")
def test_supports_definition() -> None:
    """Related definitions are supported and unrelated ones are not."""
    assert thesaurus.supports_definition("goal", "TARGET")
    assert thesaurus.supports_definition("our planet", "EARTH")
    assert not thesaurus.supports_definition("goal", "CARPET")


@pytest.mark.usefixtures("clear_cache")
def test_missing_data_explains_how_to_install() -> None:
    """The error says which command to run."""
    with (
        patch.object(wn, "Wordnet", side_effect=wn.Error("missing")),
        pytest.raises(thesaurus.ThesaurusMissingError, match="wn download"),
    ):
        thesaurus.related_words("unseen phrase")


@pytest.mark.usefixtures("installed")
def test_can_be_used_by_several_threads() -> None:
    """Lookups at the same time do not disturb each other."""
    phrases = ["goal", "servant", "pain", "party", "horse", "ship"] * 20
    thesaurus.related_words.cache_clear()
    with ThreadPoolExecutor(8) as pool:
        # Different answers avoid the cache, so every call reads the data.
        results = pool.map(
            thesaurus.supports_definition, phrases, reversed(phrases)
        )
        assert len(list(results)) == len(phrases)
