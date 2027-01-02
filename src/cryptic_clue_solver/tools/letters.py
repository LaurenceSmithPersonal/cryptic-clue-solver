"""Letter-level checks for each kind of wordplay.

Language models often make mistakes with individual letters, so these checks
decide whether wordplay really gives an answer. They ignore case, spaces,
punctuation and accents.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence


def letters_only(text: str) -> str:
    """Return the plain letters in a text, in upper case.

    Args:
        text: Any text.

    Returns:
        The letters A to Z, with accents removed.
    """
    # NFKD splits an accented letter into the letter and its accent.
    return re.sub("[^A-Z]", "", unicodedata.normalize("NFKD", text).upper())


def matches_pattern(answer: str, pattern: str) -> bool:
    """Check an answer's length and known letters.

    Args:
        answer: The answer to check.
        pattern: Known letters, with "_" for each unknown letter.

    Returns:
        True if the answer fits.
    """
    letters = letters_only(answer)
    return len(letters) == len(pattern) and all(
        known in ("_", letter)
        for known, letter in zip(pattern.upper(), letters, strict=True)
    )


def is_anagram(source: str, answer: str) -> bool:
    """Check that the answer rearranges the source letters.

    The same letters in the same order do not count.
    """
    before, after = letters_only(source), letters_only(answer)
    return before != after and sorted(before) == sorted(after)


def letter_differences(source: str, answer: str) -> tuple[str, str]:
    """Compare the letters of an attempted anagram.

    Args:
        source: The letters to rearrange.
        answer: The attempted anagram.

    Returns:
        The source letters left unused, then the extra letters in the answer.
    """
    before = Counter(letters_only(source))
    after = Counter(letters_only(answer))
    return (
        "".join((before - after).elements()),
        "".join((after - before).elements()),
    )


def is_hidden(source: str, answer: str) -> bool:
    """Check that the answer is hidden inside a longer run of letters."""
    outside, inside = letters_only(source), letters_only(answer)
    return bool(inside) and inside != outside and inside in outside


def is_reversal(source: str, answer: str) -> bool:
    """Check that the answer is the source written backwards."""
    before, after = letters_only(source), letters_only(answer)
    return bool(after) and before[::-1] == after


def is_container(outer: str, inner: str, answer: str) -> bool:
    """Check that the answer is one text placed inside another."""
    outside, inside = letters_only(outer), letters_only(inner)
    target = letters_only(answer)
    return bool(inside) and any(
        outside[:split] + inside + outside[split:] == target
        for split in range(1, len(outside))
    )


def is_charade(parts: Sequence[str], answer: str) -> bool:
    """Check that the answer is two or more parts joined in order."""
    pieces = [letters_only(part) for part in parts]
    return (
        len(pieces) > 1
        and all(pieces)
        and "".join(pieces) == letters_only(answer)
    )


def is_deletion(source: str, answer: str) -> bool:
    """Check that the answer is the source with letters removed.

    Letters may be removed from the start, middle or end, or from both ends.
    """
    before, after = letters_only(source), letters_only(answer)
    if not after or len(after) >= len(before):
        return False
    return after in before or any(
        before.startswith(after[:split]) and before.endswith(after[split:])
        for split in range(1, len(after))
    )


def is_acrostic(words: str, answer: str) -> bool:
    """Check that the first letters of the words spell the answer."""
    initials = "".join(letters_only(word)[:1] for word in words.split())
    return len(initials) > 1 and initials == letters_only(answer)


def check_wordplay(
    clue_type: str, parts: Sequence[str], answer: str
) -> bool | None:
    """Check whether wordplay gives an answer.

    Args:
        clue_type: The kind of wordplay, such as "anagram".
        parts: The text the wordplay works on. A container needs the outer
            part and then the inner part.
        answer: The proposed answer.

    Returns:
        True or False, or None if letters alone cannot decide, as for
        homophones and double definitions.
    """
    joined = " ".join(parts)
    match clue_type:
        case "anagram":
            return is_anagram(joined, answer)
        case "hidden":
            return is_hidden(joined, answer)
        case "reversal":
            return is_reversal(joined, answer)
        case "container":
            return len(parts) == 2 and is_container(*parts, answer)
        case "charade":
            return is_charade(parts, answer)
        case "deletion":
            return is_deletion(joined, answer)
        case "acrostic":
            return is_acrostic(joined, answer)
    return None
