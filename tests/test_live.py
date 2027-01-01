"""Tests against real models.

Run them with: uv run pytest -m live
"""

import pytest
from langchain_core.tools import tool

from cryptic_clue_solver.config import Settings, load_catalogue
from cryptic_clue_solver.llm import create_chat_model, explain_model_errors
from cryptic_clue_solver.models import Clue
from cryptic_clue_solver.solver.graph import solve

pytestmark = pytest.mark.live


@tool
def count_letters(word: str) -> int:
    """Count the letters in a word."""
    return len(word)


@pytest.mark.parametrize("model_id", ["gpt-oss-20b", "hf-economy"])
async def test_reply_and_tool_call(model_id: str) -> None:
    """A local and a remote model can both reply and call a tool."""
    option = load_catalogue().get(model_id)
    model = create_chat_model(option, Settings())
    with explain_model_errors(option):
        reply = await model.ainvoke("Reply with the single word: ready")
        request = await model.bind_tools([count_letters]).ainvoke(
            "Use the tool to count the letters in 'crossword'."
        )
    assert "ready" in str(reply.content).lower()
    assert request.tool_calls[0]["name"] == "count_letters"


@pytest.mark.parametrize("model_id", ["gpt-oss-20b", "hf-economy"])
async def test_solves_a_clue(model_id: str) -> None:
    """The whole solver works with real models."""
    result = await solve(
        Clue.parse("Sailor to obtain goal (6)"),
        load_catalogue().get(model_id),
        Settings(),
    )
    assert result.solution is not None
    assert result.solution.answer.upper() == "TARGET"
