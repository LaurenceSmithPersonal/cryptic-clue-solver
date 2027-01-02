"""Search the word and phrase lists."""

import re
from collections import defaultdict
from collections.abc import Iterable
from functools import lru_cache
from importlib import resources
from typing import Self

from cryptic_clue_solver.tools.letters import (
    letter_differences,
    letters_only,
)


class WordList:
    """Words and phrases that can be searched by pattern or letters."""

    def __init__(self, entries: Iterable[str]) -> None:
        """Index the entries.

        Args:
            entries: Words and phrases, spelled as they should be shown.
        """
        self._by_length: dict[int, dict[str, str]] = defaultdict(dict)
        for entry in entries:
            letters = letters_only(entry)
            # The first spelling is kept when several share the same letters.
            self._by_length[len(letters)].setdefault(letters, entry)

    @classmethod
    @lru_cache
    def load(cls) -> Self:
        """Load the lists supplied with the application."""
        folder = resources.files("cryptic_clue_solver") / "data"
        return cls(
            line
            for name in ("words.txt", "phrases.txt")
            for line in (folder / name)
            .read_text(encoding="utf-8")
            .splitlines()
        )

    def __contains__(self, text: str) -> bool:
        """Return whether a word or phrase is listed."""
        letters = letters_only(text)
        return letters in self._by_length.get(len(letters), {})

    def matching(self, pattern: str) -> list[str]:
        """Find entries that fit known letters.

        Args:
            pattern: Known letters, with "_" for each unknown letter.

        Returns:
            Matching words and phrases.
        """
        expression = re.compile(pattern.upper().replace("_", "."))
        return [
            entry
            for letters, entry in self._by_length.get(
                len(pattern), {}
            ).items()
            if expression.fullmatch(letters)
        ]

    def anagrams(self, source: str) -> list[str]:
        """Find entries that use exactly the letters of a text.

        Args:
            source: The letters to rearrange.

        Returns:
            Matching words and phrases, leaving out the source itself.
        """
        letters = letters_only(source)
        wanted = sorted(letters)
        return [
            entry
            for candidate, entry in self._by_length.get(
                len(letters), {}
            ).items()
            if candidate != letters and sorted(candidate) == wanted
        ]


def explain_wrong_anagram(source: str, answer: str) -> str:
    """Say how an attempted anagram is wrong.

    Models often misspell an answer they have already been given, so this
    names the letters at fault and repeats the real anagrams.

    Args:
        source: The letters to rearrange.
        answer: The attempted anagram.

    Returns:
        The unused letters, extra letters and listed anagrams.
    """
    unused, extra = letter_differences(source, answer)
    listed = ", ".join(WordList.load().anagrams(source))
    return (
        f"Unused letters: {' '.join(unused) or 'none'}. "
        f"Extra letters: {' '.join(extra) or 'none'}. "
        f"Listed anagrams: {listed or 'none'}."
    )
