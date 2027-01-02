"""Tests for the solver graph, using a scripted model."""

import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from cryptic_clue_solver.config import ModelOption, Settings
from cryptic_clue_solver.models import Clue, Solution
from cryptic_clue_solver.solver.graph import solve
from cryptic_clue_solver.solver.prompts import CLOSING
from cryptic_clue_solver.solver.toolbox import SUBMIT

MakeSolution = Callable[..., Solution]


class ScriptedModel(BaseChatModel):
    """A model that gives prepared replies, repeating the last one."""

    replies: list[AIMessage]
    requests: list[list[BaseMessage]] = []
    delay: float = 0
    cancelled: bool = False
    offered: list[list[str]] = []

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedModel":
        """Record which tools are offered."""
        self.offered.append([tool.name for tool in tools])
        return self

    def _generate(self, *args: Any, **kwargs: Any) -> ChatResult:
        raise NotImplementedError

    async def _agenerate(
        self, messages: list[BaseMessage], *args: Any, **kwargs: Any
    ) -> ChatResult:
        self.requests.append(messages)
        try:
            await asyncio.sleep(self.delay)
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        position = min(len(self.requests), len(self.replies)) - 1
        # Each message needs its own id, or the graph would replace it.
        reply = self.replies[position].model_copy(update={"id": None})
        return ChatResult(generations=[ChatGeneration(message=reply)])


def call(name: str, arguments: dict[str, Any]) -> AIMessage:
    """Return a message that calls one tool."""
    return AIMessage(
        "", tool_calls=[{"name": name, "args": arguments, "id": name}]
    )


def submit(solution: Solution) -> AIMessage:
    """Return a message that submits a solution."""
    return call(SUBMIT, solution.model_dump(mode="json"))


@pytest.fixture
def clue(make_clue: Callable[[str], Clue]) -> Clue:
    """Return the clue used in these tests."""
    return make_clue("EARTH")


@pytest.fixture
def option() -> ModelOption:
    """Return a model option."""
    return ModelOption(id="m", label="M", provider="ollama", name="m")


@pytest.fixture
def settings() -> Settings:
    """Return settings with small limits."""
    return Settings(_env_file=None, max_attempts=3, max_model_calls=5)


async def test_solves_first_time(
    clue: Clue,
    option: ModelOption,
    settings: Settings,
    make_solution: MakeSolution,
) -> None:
    """A correct first submission is accepted."""
    model = ScriptedModel(replies=[submit(make_solution("EARTH"))])
    result = await solve(clue, option, settings, model)
    assert (result.status, result.solution.answer) == ("solved", "EARTH")
    assert (result.attempts, result.model_calls) == (1, 1)


async def test_uses_tools_before_submitting(
    clue: Clue,
    option: ModelOption,
    settings: Settings,
    make_solution: MakeSolution,
) -> None:
    """Tool results are returned to the model."""
    model = ScriptedModel(
        replies=[
            call("find_anagrams", {"text": "heart"}),
            submit(make_solution("EARTH")),
        ]
    )
    result = await solve(clue, option, settings, model)
    answer = model.requests[1][-1]
    assert isinstance(answer, ToolMessage)
    assert "earth" in answer.content.lower()
    assert (result.attempts, result.model_calls) == (1, 2)


async def test_retries_with_reason(
    clue: Clue,
    option: ModelOption,
    settings: Settings,
    make_solution: MakeSolution,
) -> None:
    """A rejected solution is explained and can be corrected."""
    wrong = make_solution("EARTH", answer="WORLD")
    model = ScriptedModel(
        replies=[submit(wrong), submit(make_solution("EARTH"))]
    )
    result = await solve(clue, option, settings, model)
    assert "do not give WORLD" in model.requests[1][-1].content
    assert (result.status, result.attempts) == ("solved", 2)


async def test_gives_up_with_best_solution(
    clue: Clue,
    option: ModelOption,
    settings: Settings,
    make_solution: MakeSolution,
) -> None:
    """After the last attempt, the least bad solution is returned."""
    better = make_solution("EARTH", wordplay="")
    worse = make_solution("EARTH", answer="WORLD", definition="on")
    model = ScriptedModel(
        replies=[submit(worse), submit(better), submit(worse)]
    )
    result = await solve(clue, option, settings, model)
    assert (result.status, result.attempts) == ("unverified", 3)
    assert result.solution.answer == "EARTH"
    assert result.problems


async def test_invalid_submission_is_explained(
    clue: Clue,
    option: ModelOption,
    settings: Settings,
    make_solution: MakeSolution,
) -> None:
    """Missing fields are reported to the model."""
    model = ScriptedModel(
        replies=[
            call(SUBMIT, {"answer": "EARTH"}),
            submit(make_solution("EARTH")),
        ]
    )
    result = await solve(clue, option, settings, model)
    assert "definition" in model.requests[1][-1].content
    assert result.status == "solved"


async def test_plain_text_replies_run_out(
    clue: Clue, option: ModelOption, settings: Settings
) -> None:
    """A model that never submits a solution fails."""
    model = ScriptedModel(replies=[AIMessage("It is EARTH")])
    result = await solve(clue, option, settings, model)
    assert (result.status, result.attempts) == ("failed", 3)
    assert result.solution is None


async def test_model_calls_are_limited(
    clue: Clue, option: ModelOption, settings: Settings
) -> None:
    """Endless research stops, after a request for an answer."""
    model = ScriptedModel(replies=[call("find_words", {"pattern": "E____"})])
    result = await solve(clue, option, settings, model)
    assert (result.status, result.model_calls) == ("failed", 5)
    asked = [request[-1].content == CLOSING for request in model.requests]
    assert asked == [False, False, False, True, True]
    assert [SUBMIT] in model.offered


async def test_other_calls_beside_submission_get_replies(
    clue: Clue,
    option: ModelOption,
    settings: Settings,
    make_solution: MakeSolution,
) -> None:
    """Every tool call is answered, as model services require."""
    mixed = submit(make_solution("EARTH", answer="WORLD"))
    mixed.tool_calls.append(
        {"name": "find_words", "args": {"pattern": "E____"}, "id": "extra"}
    )
    model = ScriptedModel(replies=[mixed, submit(make_solution("EARTH"))])
    await solve(clue, option, settings, model)
    replies = [
        m.tool_call_id
        for m in model.requests[1]
        if isinstance(m, ToolMessage)
    ]
    assert replies == [SUBMIT, "extra"]


async def test_cancelling_stops_the_model(
    clue: Clue, option: ModelOption, settings: Settings
) -> None:
    """Cancelling a solve cancels the request in progress."""
    model = ScriptedModel(replies=[AIMessage("")], delay=30)
    task = asyncio.create_task(solve(clue, option, settings, model))
    while not model.requests:
        await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert model.cancelled


async def test_reports_progress_without_clues(
    clue: Clue,
    option: ModelOption,
    settings: Settings,
    make_solution: MakeSolution,
) -> None:
    """Each step is reported, without saying what was found."""
    model = ScriptedModel(
        replies=[
            call("find_anagrams", {"text": "heart"}),
            submit(make_solution("EARTH")),
        ]
    )
    messages: list[str] = []
    await solve(clue, option, settings, model, messages.append)
    assert len(messages) == 5
    assert not any("earth" in text.lower() for text in messages)
