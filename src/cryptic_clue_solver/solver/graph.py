"""The solver: propose a solution, verify it, and retry if it fails."""

from collections.abc import Callable
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode
from pydantic import ValidationError

from cryptic_clue_solver.config import ModelOption, Settings
from cryptic_clue_solver.llm import create_chat_model, explain_model_errors
from cryptic_clue_solver.models import Clue, Solution, SolveResult
from cryptic_clue_solver.solver import prompts
from cryptic_clue_solver.solver.toolbox import (
    SUBMIT,
    research_tools,
    submit_solution,
)
from cryptic_clue_solver.solver.verification import verify

# Calls kept back at the end for submitting an answer and correcting it.
_CLOSING_CALLS = 2

_FIRST_PROGRESS = "Reading the clue"
# What happens after each step of the graph. These are shown to the user, so
# they must not say anything about the solution.
_PROGRESS = {
    "propose": "Looking something up or checking an idea",
    "tools": "Thinking about what it found",
    "verify": "That idea failed a check, so it is trying again",
}


class SolverState(TypedDict):
    """Information passed between the steps of the graph.

    Attributes:
        clue: The clue being solved.
        messages: The conversation with the model.
        result: The best solution so far, with running totals.
    """

    clue: Clue
    messages: Annotated[list[AnyMessage], add_messages]
    result: SolveResult


def _submission(message: AnyMessage) -> dict[str, Any] | None:
    """Return the submit_solution call in a message, if there is one."""
    calls = message.tool_calls if isinstance(message, AIMessage) else []
    return next((call for call in calls if call["name"] == SUBMIT), None)


def _describe_errors(error: ValidationError) -> list[str]:
    """List the fields that a submission got wrong."""
    return [
        f"{'.'.join(map(str, item['loc']))}: {item['msg']}"
        for item in error.errors()
    ]


def _better(new: SolveResult, old: SolveResult) -> SolveResult:
    """Return whichever result has the better solution.

    A later solution wins a tie, because it was made with more feedback.
    """
    if new.solution is None:
        return old
    if old.solution is None or len(new.problems) <= len(old.problems):
        return new
    return old


def _assess(clue: Clue, arguments: dict[str, Any]) -> SolveResult:
    """Check the arguments of a submit_solution call."""
    try:
        solution = Solution.model_validate(arguments)
    except ValidationError as error:
        return SolveResult(status="failed", problems=_describe_errors(error))
    report = verify(clue, solution)
    return SolveResult(
        status="unverified" if report.problems else "solved",
        solution=solution,
        confidence=report.confidence,
        problems=report.problems,
    )


def _verify_step(state: SolverState) -> dict[str, Any]:
    """Check the submitted solution and reply to the agent."""
    message = state["messages"][-1]
    submission = _submission(message)
    previous = state["result"]
    if submission is None:
        # The model answered in plain text, which counts as an attempt so
        # that it cannot do so forever.
        reply: list[AnyMessage] = [HumanMessage(prompts.NOT_SUBMITTED)]
        best = previous
    else:
        latest = _assess(state["clue"], submission["args"])
        best = _better(latest, previous)
        text = (
            prompts.rejection(latest.problems)
            if latest.problems
            else "Accepted."
        )
        # Model services require a reply to every tool call.
        reply = [
            ToolMessage(
                text if call is submission else "Not run.",
                tool_call_id=call["id"],
            )
            for call in message.tool_calls
        ]
    totals = {
        "attempts": previous.attempts + 1,
        "model_calls": previous.model_calls,
    }
    return {"messages": reply, "result": best.model_copy(update=totals)}


def build_solver(
    model: BaseChatModel, max_attempts: int, max_model_calls: int
) -> CompiledStateGraph:
    """Build the solver graph.

    Args:
        model: A chat model that supports tools.
        max_attempts: How many solutions may be submitted.
        max_model_calls: How many requests may be made to the model.

    Returns:
        A graph that takes and returns a SolverState.
    """
    tools = research_tools()
    agent = model.bind_tools([*tools, submit_solution])
    # Some models research until they run out of calls, so the last calls
    # offer nothing else to do but submit.
    closer = model.bind_tools([submit_solution])

    async def propose(state: SolverState) -> dict[str, Any]:
        """Ask the model for its next step."""
        result = state["result"]
        messages = state["messages"]
        if max_model_calls - result.model_calls <= _CLOSING_CALLS:
            messages = [*messages, HumanMessage(prompts.CLOSING)]
            reply = await closer.ainvoke(messages)
        else:
            reply = await agent.ainvoke(messages)
        counted = result.model_copy(
            update={"model_calls": result.model_calls + 1}
        )
        return {"messages": [reply], "result": counted}

    def after_propose(
        state: SolverState,
    ) -> Literal["tools", "verify", "__end__"]:
        """Choose between research, checking a solution and stopping."""
        message = state["messages"][-1]
        if not message.tool_calls or _submission(message):
            return "verify"
        if state["result"].model_calls >= max_model_calls:
            return END
        return "tools"

    def after_verify(state: SolverState) -> Literal["propose", "__end__"]:
        """Stop when solved or when a limit is reached."""
        result = state["result"]
        finished = (
            result.status == "solved"
            or result.attempts >= max_attempts
            or result.model_calls >= max_model_calls
        )
        return END if finished else "propose"

    graph = StateGraph(SolverState)
    graph.add_node("propose", propose)
    graph.add_node("tools", ToolNode(tools, handle_tool_errors=True))
    graph.add_node("verify", _verify_step)
    graph.add_edge(START, "propose")
    graph.add_conditional_edges("propose", after_propose)
    graph.add_edge("tools", "propose")
    graph.add_conditional_edges("verify", after_verify)
    return graph.compile()


async def solve(
    clue: Clue,
    option: ModelOption,
    settings: Settings,
    model: BaseChatModel | None = None,
    on_progress: Callable[[str], None] | None = None,
) -> SolveResult:
    """Solve a clue.

    Cancelling the task that runs this also cancels the model request.

    Args:
        clue: The clue to solve.
        option: The configured model to use.
        settings: Settings holding the limits and connection details.
        model: A ready-made model to use instead of creating one.
        on_progress: Called with a short message as each step starts.

    Returns:
        The best solution found and how it was reached.

    Raises:
        ModelUnavailableError: If the model cannot be used.
    """
    solver = build_solver(
        model or create_chat_model(option, settings),
        settings.max_attempts,
        settings.max_model_calls,
    )
    start: SolverState = {
        "clue": clue,
        "messages": [
            SystemMessage(prompts.system_prompt()),
            HumanMessage(prompts.clue_prompt(clue)),
        ],
        "result": SolveResult(status="failed"),
    }
    # Each model call is followed by at most one other step.
    limit = 2 * settings.max_model_calls + 1
    report = on_progress or (lambda _: None)
    report(_FIRST_PROGRESS)
    final = start
    with explain_model_errors(option):
        async for mode, chunk in solver.astream(
            start,
            {"recursion_limit": limit},
            stream_mode=["updates", "values"],
        ):
            if mode == "values":
                final = chunk
            else:
                for step in chunk:
                    report(_PROGRESS[step])
    return final["result"]
