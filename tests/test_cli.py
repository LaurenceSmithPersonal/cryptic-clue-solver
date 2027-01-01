"""Tests for the command line."""

import json
from collections.abc import Callable
from unittest.mock import AsyncMock

import pytest

from cryptic_clue_solver import cli
from cryptic_clue_solver.llm import ModelUnavailableError
from cryptic_clue_solver.models import Solution, SolveResult

CLUE = "Pain felt by some teachers (4)"


@pytest.fixture
def solver(
    make_solution: Callable[..., Solution], monkeypatch: pytest.MonkeyPatch
) -> AsyncMock:
    """Replace the solver with one that always answers ACHE."""
    result = SolveResult(
        status="solved", solution=make_solution("ACHE"), confidence="high"
    )
    mock = AsyncMock(return_value=result)
    monkeypatch.setattr(cli, "solve", mock)
    return mock


def test_solves_clue(
    solver: AsyncMock, capsys: pytest.CaptureFixture[str]
) -> None:
    """The chosen clue, model and letters are used and the result printed."""
    cli.main([CLUE, "--model", "hf-economy", "--letters", "A__E"])
    clue, option, _ = solver.await_args.args
    assert str(clue) == CLUE
    assert clue.known_letters == "A__E"
    assert option.id == "hf-economy"
    printed = json.loads(capsys.readouterr().out)
    assert printed["solution"]["answer"] == "ACHE"


def test_blank_letters(solver: AsyncMock) -> None:
    """VS Code passes an empty string when no letters are known."""
    cli.main([CLUE, "--letters", ""])
    assert solver.await_args.args[0].known_letters is None


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["No letter count"], "Add the letter count"),
        ([CLUE, "--model", "missing"], "missing"),
    ],
)
def test_invalid_input(
    solver: AsyncMock, arguments: list[str], message: str
) -> None:
    """Invalid input gives a message and never reaches the model."""
    with pytest.raises(SystemExit, match=message):
        cli.main(arguments)
    solver.assert_not_awaited()


def test_model_unavailable(solver: AsyncMock) -> None:
    """A model failure is shown as a message."""
    solver.side_effect = ModelUnavailableError("Start Ollama")
    with pytest.raises(SystemExit, match="Start Ollama"):
        cli.main([CLUE])
