"""Instructions for the solving agent."""

from cryptic_clue_solver.models import Clue
from cryptic_clue_solver.tools.reference import clue_type_guides

_RULES = """You are an expert solver of British cryptic crosswords.

A cryptic clue has a definition at its start or end. The rest is wordplay \
that gives the same answer another way. Every word should have a purpose.

Clue types:
{types}

How to work:
1. Consider both ends of the clue as the definition.
2. Look for indicators and decide the clue type.
3. Use the tools to look things up and to check letters. Do not trust your \
own spelling or letter counting.
4. Call submit_solution. If it is rejected, fix the problems and submit \
again, or try a different answer.

Always finish by calling submit_solution, not by writing the answer as text. \
Quote the definition and indicators exactly as printed in the clue. In \
wordplay, explain where every part comes from.
If wordplay types are combined, choose the last step that produces the \
answer and give the parts after any earlier steps. For example, MATE \
(anagram of "team") + S is a charade with parts MATE and S."""

CLOSING = (
    "Stop researching. Call submit_solution now with your best answer."
)
NOT_SUBMITTED = "Call submit_solution to give your answer."


def system_prompt() -> str:
    """Return the agent's standing instructions."""
    types = "\n".join(
        f"- {guide.type}: {guide.description} Example: "
        f'"{guide.example.clue}" = {guide.example.answer}. '
        f"{guide.example.wordplay}"
        for guide in clue_type_guides()
    )
    return _RULES.format(types=types)


def clue_prompt(clue: Clue) -> str:
    """Return the request to solve one clue.

    Args:
        clue: The clue to solve.
    """
    lines = [f"Clue: {clue}", f"Total letters: {clue.length}"]
    if clue.known_letters:
        lines.append(f"Known letters: {clue.known_letters}")
    return "\n".join(lines)


def rejection(problems: list[str]) -> str:
    """Return the reply to a solution that failed its checks.

    Args:
        problems: What was wrong with it.
    """
    listed = "\n".join(f"- {problem}" for problem in problems)
    return f"Rejected:\n{listed}\nFix this or try a different answer."
