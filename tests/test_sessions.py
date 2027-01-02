"""Tests for sessions, using a stand-in solver."""

import asyncio
from collections.abc import Callable

import pytest

from cryptic_clue_solver.config import ModelOption, Settings
from cryptic_clue_solver.llm import ModelUnavailableError
from cryptic_clue_solver.models import Clue, Solution, SolveResult
from cryptic_clue_solver.sessions import (
    Session,
    SessionStateError,
    SessionStatus,
    SessionStore,
)

MakeClue = Callable[[str], Clue]


class FakeSolver:
    """A solver that waits, then returns a result or raises an error."""

    def __init__(self, outcome: SolveResult | Exception) -> None:
        """Set what each solve leads to."""
        self.outcome = outcome
        self.delay = 0.0
        self.calls: list[Clue] = []
        self.stopped = 0

    async def __call__(
        self,
        clue: Clue,
        option: ModelOption,
        settings: Settings,
        *,
        on_progress: Callable[[str], None] | None = None,
    ) -> SolveResult:
        """Pretend to solve a clue."""
        self.calls.append(clue)
        on_progress("Working")
        try:
            await asyncio.sleep(self.delay)
        except asyncio.CancelledError:
            self.stopped += 1
            raise
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


@pytest.fixture
def solver(make_solution: Callable[..., Solution]) -> FakeSolver:
    """Return a solver that answers EARTH."""
    return FakeSolver(
        SolveResult(
            status="solved",
            solution=make_solution("EARTH"),
            confidence="high",
        )
    )


@pytest.fixture
def session(solver: FakeSolver, make_clue: MakeClue) -> Session:
    """Return a session that has not been started."""
    option = ModelOption(id="m", label="M", provider="ollama", name="m")
    settings = Settings(_env_file=None)
    return Session(make_clue("EARTH"), option, 5, settings, solver)


async def finish(session: Session) -> SessionStatus:
    """Wait until solving ends and return the status."""
    async for view in session.watch():
        status = view.status
    return status


async def test_hints_are_revealed_one_at_a_time(session: Session) -> None:
    """Only the hints asked for are visible."""
    session.start()
    assert await finish(session) == SessionStatus.READY
    assert session.view().hints == []
    for number in range(1, 6):
        session.reveal(number)
        session.reveal(number)
        assert len(session.view().hints) == number
    assert "EARTH" in session.view().hints[-1].text
    assert session.view().next_hint is None


async def test_hints_cannot_be_skipped(session: Session) -> None:
    """The answer cannot be fetched early."""
    session.start()
    with pytest.raises(SessionStateError, match="no hints"):
        session.reveal(1)
    await finish(session)
    with pytest.raises(SessionStateError, match="one at a time"):
        session.reveal(5)
    assert session.view().hints == []


async def test_progress_is_followed(session: Session) -> None:
    """Watching gives each change and then stops."""
    session.start()
    messages = [view.message async for view in session.watch()]
    assert "Working" in messages
    assert session.view().status == SessionStatus.READY


@pytest.mark.parametrize("wait", [0, 0.01])
async def test_cancelling(
    session: Session, solver: FakeSolver, wait: float
) -> None:
    """Cancelling stops the work, even before it has begun."""
    solver.delay = 30
    session.start()
    await asyncio.sleep(wait) if wait else None
    await session.cancel()
    assert session.view().status == SessionStatus.CANCELLED
    assert solver.stopped == len(solver.calls)


async def test_time_limit(
    session: Session, solver: FakeSolver
) -> None:
    """Running out of time stops the work and says so."""
    solver.delay = 30
    session._time_limit = 1
    session.start()
    assert await finish(session) == SessionStatus.TIMED_OUT
    assert solver.stopped == 1
    assert "within" in session.view().message


@pytest.mark.parametrize(
    ("outcome", "message"),
    [
        (ModelUnavailableError("Start Ollama"), "Start Ollama"),
        (TimeoutError("from a library"), "Something went wrong"),
        (ValueError("secret detail"), "Something went wrong"),
        (SolveResult(status="failed"), "No solution was found"),
    ],
)
async def test_failures(
    session: Session,
    solver: FakeSolver,
    outcome: SolveResult | Exception,
    message: str,
) -> None:
    """Each failure has a suitable message."""
    solver.outcome = outcome
    session.start()
    assert await finish(session) == SessionStatus.FAILED
    assert message in session.view().message


async def test_answer_that_does_not_fit_is_a_failure(
    session: Session,
    solver: FakeSolver,
    make_solution: Callable[..., Solution],
) -> None:
    """No hints are given for an answer of the wrong length."""
    solver.outcome = SolveResult(
        status="unverified", solution=make_solution("EARTH", answer="EARTHS")
    )
    session.start()
    assert await finish(session) == SessionStatus.FAILED


async def test_uncertain_solution_has_warning(
    session: Session, solver: FakeSolver
) -> None:
    """Low confidence gives hints with a warning."""
    solver.outcome = solver.outcome.model_copy(update={"confidence": "low"})
    session.start()
    assert await finish(session) == SessionStatus.READY
    assert "may be wrong" in session.view().warning


async def test_letters_that_fit_keep_the_hints(
    session: Session, solver: FakeSolver
) -> None:
    """The clue is not solved again if the answer still fits."""
    session.start()
    await finish(session)
    session.reveal(1)
    session.update_known_letters("E___H")
    view = session.view()
    assert (view.status, len(view.hints)) == (SessionStatus.READY, 1)
    assert view.known_letters == "E___H"
    assert len(solver.calls) == 1


async def test_letters_that_do_not_fit_solve_again(
    session: Session, solver: FakeSolver
) -> None:
    """A clash starts again with the new letters and no hints."""
    session.start()
    await finish(session)
    session.reveal(1)
    session.update_known_letters("W____")
    assert session.view().status == SessionStatus.SOLVING
    assert session.view().hints == []
    with pytest.raises(SessionStateError, match="cancel"):
        session.update_known_letters(None)
    await finish(session)
    assert [clue.known_letters for clue in solver.calls] == [None, "W____"]


async def test_store_drops_the_oldest(
    solver: FakeSolver, make_clue: MakeClue
) -> None:
    """A full store makes room and stops the dropped solve."""
    solver.delay = 30
    store = SessionStore(Settings(_env_file=None), solver, most=1)
    option = ModelOption(id="m", label="M", provider="ollama", name="m")
    first = await store.create(make_clue("EARTH"), option, 5)
    await asyncio.sleep(0.01)
    second = await store.create(make_clue("ACHE"), option, 5)
    with pytest.raises(KeyError):
        store.get(first.id)
    assert first.view().status == SessionStatus.CANCELLED
    await asyncio.sleep(0.01)
    await store.close()
    assert second.view().status == SessionStatus.CANCELLED
    assert solver.stopped == 2
