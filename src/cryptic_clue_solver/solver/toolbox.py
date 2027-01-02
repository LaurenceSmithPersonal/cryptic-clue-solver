"""Tools that the solving agent can call."""

from langchain_core.tools import BaseTool, tool

from cryptic_clue_solver.models import ClueType, Solution
from cryptic_clue_solver.tools import letters, reference, thesaurus
from cryptic_clue_solver.tools.words import (
    WordList,
    explain_wrong_anagram,
)

# Long lists use up a local model's limited context.
MAX_RESULTS = 40

SUBMIT = "submit_solution"


def _listing(items: list[str]) -> str:
    """Format results, noting when some are left out."""
    if not items:
        return "Nothing found."
    text = ", ".join(items[:MAX_RESULTS])
    extra = len(items) - MAX_RESULTS
    return f"{text} (and {extra} more)" if extra > 0 else text


@tool
def check_wordplay(clue_type: ClueType, parts: list[str], answer: str) -> str:
    """Check letter by letter that wordplay gives an answer.

    Args:
        clue_type: The kind of wordplay.
        parts: What it works on. container: outer then inner. charade: each
            piece in order. Other types: the source word or words.
        answer: The proposed answer.
    """
    result = letters.check_wordplay(clue_type, parts, answer)
    if result is None:
        return "This type cannot be checked from letters alone."
    if result:
        return "Correct."
    message = "Wrong: the letters do not work."
    if clue_type == ClueType.ANAGRAM:
        message += f" {explain_wrong_anagram(' '.join(parts), answer)}"
    return message


@tool
def find_anagrams(text: str) -> str:
    """Find words and phrases that use exactly the letters of a text.

    Args:
        text: The letters to rearrange.
    """
    found = WordList.load().anagrams(text)
    if not found:
        return _listing(found)
    return f"{_listing(found)}. Copy the spelling letter for letter."


@tool
def find_words(pattern: str) -> str:
    """Find words and phrases that fit known letters.

    Args:
        pattern: One character per letter with _ for unknown, such as A__E.
            Most useful when some letters are known.
    """
    return _listing(WordList.load().matching(pattern.replace(" ", "")))


@tool
def find_synonyms(phrase: str, length: int | None = None) -> str:
    """Find synonyms, examples and broader terms for a word or phrase.

    Args:
        phrase: A word or short phrase from the clue.
        length: Only return words with this many letters.
    """
    return _listing(
        [
            word
            for word in thesaurus.related_words(phrase)
            if length is None or len(letters.letters_only(word)) == length
        ]
    )


@tool
def look_up_cryptic_meaning(phrase: str) -> str:
    """Look up what a clue word often means in cryptic crosswords.

    Args:
        phrase: A word or phrase from the clue, such as "sailor" or "broken".
    """
    short_forms = _listing(reference.abbreviations_for(phrase))
    indicates = _listing(list(reference.clue_types_for(phrase)))
    return f"Short forms: {short_forms} Can indicate: {indicates}"


@tool(SUBMIT, args_schema=Solution)
def submit_solution(**_: object) -> str:
    """Submit your solution to be checked. Call this once you have one."""
    # The graph checks submissions itself, so this never runs.
    raise NotImplementedError


def research_tools() -> list[BaseTool]:
    """Return the tools that gather or check information."""
    return [
        check_wordplay,
        find_anagrams,
        find_words,
        find_synonyms,
        look_up_cryptic_meaning,
    ]
