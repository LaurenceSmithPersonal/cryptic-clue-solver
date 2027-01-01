"""Find related words using Open English WordNet."""

import re
from functools import lru_cache
from threading import RLock

import wn
from wn.morphy import Morphy

from cryptic_clue_solver.tools.letters import letters_only

# The "+" edition includes names of people and places, which are common
# answers.
LEXICON = "oewn:2025+"

# Words that say little about what a definition means.
_MINOR_WORDS = frozenset(
    "a an and any at by for from in is it its my of on one or our so some "
    "that the their this to was where which who with your".split()
)

# Words too general to link a definition to an answer.
_VAGUE_WORDS = frozenset(
    "act body group kind long part person piece place quality someone "
    "something state thing type".split()
)

# How far to follow "is a kind of" links. Beyond this, terms become too
# general to be evidence.
_MAX_LEVELS = 4

# The database connection is shared, but cannot serve two threads at once. The
# lock is re-entrant because the public functions call each other.
_DATABASE_LOCK = RLock()


class ThesaurusMissingError(RuntimeError):
    """Raised when the WordNet data has not been installed."""


@lru_cache
def _wordnet() -> wn.Wordnet:
    """Open WordNet.

    Raises:
        ThesaurusMissingError: If the data has not been installed.
    """
    # LangGraph runs tools in worker threads, which share the database.
    wn.config.allow_multithreading = True
    try:
        return wn.Wordnet(LEXICON, lemmatizer=Morphy())
    except wn.Error as error:
        raise ThesaurusMissingError(
            "The thesaurus is not installed. Run: "
            f'uv run python -m wn download "{LEXICON}"'
        ) from error


def _key_words(text: str) -> list[str]:
    """Return the words in a text that carry its meaning."""
    words = re.findall(r"[a-z']+", text.lower())
    return [word for word in words if word not in _MINOR_WORDS]


def _senses(phrase: str) -> list[wn.Synset]:
    """Find meanings of a phrase, ignoring minor words at the start."""
    words = re.findall(r"[a-z'-]+", phrase.lower())
    while words:
        if found := _wordnet().synsets(" ".join(words)):
            return found
        if words[0] not in _MINOR_WORDS:
            break
        words = words[1:]
    return []


@lru_cache(maxsize=512)
def related_words(phrase: str) -> tuple[str, ...]:
    """Find synonyms and closely related words.

    Args:
        phrase: A word or short phrase.

    Returns:
        Synonyms first, then examples of it, then broader terms.
    """
    with _DATABASE_LOCK:
        senses = _senses(phrase)
        groups = [
            senses,
            [
                near
                for sense in senses
                for near in sense.get_related("similar")
            ],
            [narrow for sense in senses for narrow in sense.hyponyms()],
            [broad for sense in senses for broad in sense.hypernyms()],
        ]
        # A dictionary removes duplicates but keeps the order.
        found = dict.fromkeys(
            lemma
            for group in groups
            for sense in group
            for lemma in sense.lemmas()
        )
    return tuple(
        word for word in found if letters_only(word) != letters_only(phrase)
    )


def _base_forms(words: list[str]) -> set[str]:
    """Return words with their singular and other dictionary forms."""
    morphy = Morphy()
    return {
        form
        for word in words
        for forms in (morphy(word).values(), [{word}])
        for group in forms
        for form in group
    }


def _broader_terms(answer: str) -> set[str]:
    """Return everything the answer is a kind of, in lower case."""
    level = _senses(answer)
    found: set[str] = set()
    for _ in range(_MAX_LEVELS):
        level = [broad for sense in level for broad in sense.hypernyms()]
        found.update(
            lemma.lower() for sense in level for lemma in sense.lemmas()
        )
    return found


def _find_support(definition: str, answer: str) -> bool:
    """Look for evidence, without locking the database."""
    target = letters_only(answer)
    key_words = [
        word for word in _key_words(definition) if word not in _VAGUE_WORDS
    ]
    if any(
        letters_only(word) == target
        for phrase in (definition, *key_words)
        for word in related_words(phrase)
    ):
        return True
    wanted = _base_forms(key_words)
    if wanted & _broader_terms(answer):
        return True
    return any(
        wanted & _base_forms(_key_words(sense.definition() or ""))
        for sense in _senses(answer)
    )


def supports_definition(definition: str, answer: str) -> bool:
    """Look for evidence that a definition describes an answer.

    A result of False means only that no evidence was found, because crossword
    definitions are often too loose for a thesaurus.

    Args:
        definition: The definition from the clue.
        answer: The proposed answer.

    Returns:
        True if the two are related, if the answer is a kind of the thing
        defined, or if the dictionary meaning of the answer uses a key word
        from the definition.
    """
    with _DATABASE_LOCK:
        return _find_support(definition, answer)
