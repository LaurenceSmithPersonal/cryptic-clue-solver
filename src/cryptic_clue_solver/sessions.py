"""Keep each user's clue, its hidden solution and the running solve."""

import asyncio
import logging
import secrets
import time
from collections.abc import AsyncIterator, Callable
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel

from cryptic_clue_solver.config import ModelOption, Settings
from cryptic_clue_solver.hints import HINT_TITLES, Hint, build_hints
from cryptic_clue_solver.llm import ModelUnavailableError
from cryptic_clue_solver.models import Clue, Confidence, SolveResult
from cryptic_clue_solver.solver.verification import fit_problems

_LOG = logging.getLogger(__name__)

# Sessions are kept in memory, so the oldest are dropped beyond this many.
_MOST_SESSIONS = 200

_UNCERTAIN = (
    "This solution is uncertain, so the hints may be wrong. Adding letters "
    "from crossing answers may help."
)


class Solver(Protocol):
    """A function that solves a clue, such as solver.graph.solve."""

    async def __call__(
        self,
        clue: Clue,
        option: ModelOption,
        settings: Settings,
        *,
        on_progress: Callable[[str], None] | None = None,
    ) -> SolveResult:
        """Solve a clue, reporting progress."""


class SessionStatus(StrEnum):
    """What is happening in a session."""

    SOLVING = "solving"
    READY = "ready"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    FAILED = "failed"


class SessionStateError(RuntimeError):
    """Raised with a message when an action is not possible at present."""


class SessionView(BaseModel):
    """Everything about a session that the browser may see.

    Attributes:
        id: The session's id.
        clue: The clue as printed.
        known_letters: Known letters, if any.
        model: Label of the model used.
        status: What is happening.
        message: Progress, or why the solve ended without hints.
        elapsed: Seconds spent solving.
        time_limit: Seconds allowed.
        warning: A caution about an uncertain solution, if needed.
        hints: The hints revealed so far.
        next_hint: Title of the next hint, or None if there is not one.
        total_hints: Number of hints there are in all.
    """

    id: str
    clue: str
    known_letters: str | None
    model: str
    status: SessionStatus
    message: str
    elapsed: float
    time_limit: int
    warning: str | None
    hints: list[Hint]
    next_hint: str | None
    total_hints: int = len(HINT_TITLES)


class Session:
    """One clue being worked on by one user."""

    def __init__(
        self,
        clue: Clue,
        option: ModelOption,
        time_limit: int,
        settings: Settings,
        solver: Solver,
    ) -> None:
        """Create a session. Nothing runs until start is called.

        Args:
            clue: The clue to solve.
            option: The model to use.
            time_limit: Seconds allowed for each solve.
            settings: Solver limits and connection details.
            solver: The function that solves clues.
        """
        # The id is all that protects a session, so it must be unguessable.
        self.id = secrets.token_urlsafe(16)
        self.clue = clue
        self._option = option
        self._time_limit = time_limit
        self._settings = settings
        self._solver = solver
        self._status = SessionStatus.SOLVING
        self._message = ""
        self._result: SolveResult | None = None
        self._hints: list[Hint] = []
        self._revealed = 0
        self._started = self._ended = time.monotonic()
        self._task: asyncio.Task[None] | None = None
        self._changed = asyncio.Event()

    def start(self) -> None:
        """Start solving in the background, forgetting any earlier result."""
        self._status = SessionStatus.SOLVING
        self._message = "Starting"
        self._result = None
        self._hints = []
        self._revealed = 0
        self._started = time.monotonic()
        self._task = asyncio.create_task(self._run())
        self._notify()

    async def cancel(self) -> None:
        """Stop solving and wait until it has stopped."""
        if self._task is None or self._task.done():
            return
        self._task.cancel()
        await asyncio.wait([self._task])
        # A task cancelled before its first step never runs its own handler.
        if self._status == SessionStatus.SOLVING:
            self._finish(SessionStatus.CANCELLED, "Solving was cancelled.")

    def reveal(self, number: int) -> None:
        """Reveal the next hint.

        Args:
            number: Which hint is wanted, counting from 1. Asking again for
                one already shown has no effect, so that a double click
                cannot reveal two.

        Raises:
            SessionStateError: If that hint cannot be revealed yet.
        """
        if self._status != SessionStatus.READY:
            raise SessionStateError("There are no hints for this clue yet.")
        if number > min(self._revealed + 1, len(self._hints)):
            raise SessionStateError("Hints are revealed one at a time.")
        self._revealed = max(self._revealed, number)
        self._notify()

    def update_known_letters(self, known_letters: str | None) -> None:
        """Change the known letters, solving again only if necessary.

        Args:
            known_letters: The new pattern, or None to clear it.

        Raises:
            SessionStateError: If the clue is still being solved.
            ValueError: If the pattern does not suit the clue.
        """
        if self._status == SessionStatus.SOLVING:
            raise SessionStateError("Wait for solving to end, or cancel it.")
        self.clue = Clue(
            text=self.clue.text,
            enumeration=self.clue.enumeration,
            known_letters=known_letters,
        )
        solution = self._result.solution if self._result else None
        if (
            self._status != SessionStatus.READY
            or solution is None
            or fit_problems(self.clue, solution.answer)
        ):
            self.start()
        else:
            self._notify()

    def view(self) -> SessionView:
        """Return what the browser may see."""
        ready = self._status == SessionStatus.READY
        solving = self._status == SessionStatus.SOLVING
        uncertain = (
            self._result is not None
            and self._result.confidence == Confidence.LOW
        )
        more = ready and self._revealed < len(self._hints)
        return SessionView(
            id=self.id,
            clue=str(self.clue),
            known_letters=self.clue.known_letters,
            model=self._option.label,
            status=self._status,
            message=self._message,
            elapsed=(time.monotonic() if solving else self._ended)
            - self._started,
            time_limit=self._time_limit,
            warning=_UNCERTAIN if ready and uncertain else None,
            hints=self._hints[: self._revealed],
            next_hint=HINT_TITLES[self._revealed] if more else None,
        )

    async def watch(self) -> AsyncIterator[SessionView]:
        """Yield the session now and after each change, until solved."""
        while True:
            # Taken before the view, so that no change can be missed.
            changed = self._changed
            view = self.view()
            yield view
            if view.status != SessionStatus.SOLVING:
                return
            await changed.wait()

    def _notify(self) -> None:
        """Wake everything that is watching for changes."""
        self._changed.set()
        self._changed = asyncio.Event()

    def _report(self, message: str) -> None:
        """Show a progress message."""
        self._message = message
        self._notify()

    def _finish(self, status: SessionStatus, message: str = "") -> None:
        """Record how the solve ended."""
        self._status = status
        self._message = message
        self._ended = time.monotonic()
        self._notify()

    async def _run(self) -> None:
        """Solve the clue within the time limit and record the outcome."""
        timer = asyncio.timeout(self._time_limit)
        try:
            async with timer:
                result = await self._solver(
                    self.clue,
                    self._option,
                    self._settings,
                    on_progress=self._report,
                )
                await self._accept(result)
        except asyncio.CancelledError:
            self._finish(SessionStatus.CANCELLED, "Solving was cancelled.")
            raise
        except ModelUnavailableError as error:
            self._finish(SessionStatus.FAILED, str(error))
        except Exception:
            # A library may raise its own TimeoutError, so ask the timer.
            if timer.expired():
                self._finish(
                    SessionStatus.TIMED_OUT,
                    f"No solution was found within {self._time_limit} "
                    "seconds. Try a longer limit or a faster model.",
                )
                return
            _LOG.exception("Solving failed")
            self._finish(
                SessionStatus.FAILED,
                "Something went wrong while solving. Please try again.",
            )

    async def _accept(self, result: SolveResult) -> None:
        """Store a result and prepare its hints."""
        solution = result.solution
        # An answer that does not fit the grid can only mislead.
        if solution is None or fit_problems(self.clue, solution.answer):
            self._finish(
                SessionStatus.FAILED,
                "No solution was found. Try adding known letters or choosing "
                "another model.",
            )
            return
        self._report("Preparing the hints")
        # The thesaurus reads from disk, which would hold up other requests.
        hints = await asyncio.to_thread(build_hints, self.clue, solution)
        self._result, self._hints = result, hints
        self._finish(SessionStatus.READY)


class SessionStore:
    """All current sessions."""

    def __init__(
        self, settings: Settings, solver: Solver, most: int = _MOST_SESSIONS
    ) -> None:
        """Create an empty store.

        Args:
            settings: Solver limits and connection details.
            solver: The function that solves clues.
            most: How many sessions to keep.
        """
        self._settings = settings
        self._solver = solver
        self._most = most
        self._sessions: dict[str, Session] = {}

    async def create(
        self, clue: Clue, option: ModelOption, time_limit: int
    ) -> Session:
        """Create a session and start solving.

        Args:
            clue: The clue to solve.
            option: The model to use.
            time_limit: Seconds allowed.

        Returns:
            The new session.
        """
        while len(self._sessions) >= self._most:
            oldest = self._sessions.pop(next(iter(self._sessions)))
            await oldest.cancel()
        session = Session(
            clue, option, time_limit, self._settings, self._solver
        )
        self._sessions[session.id] = session
        session.start()
        return session

    def get(self, session_id: str) -> Session:
        """Return a session.

        Raises:
            KeyError: If there is no session with that id.
        """
        return self._sessions[session_id]

    async def close(self) -> None:
        """Stop every solve, for when the server shuts down."""
        await asyncio.gather(*(s.cancel() for s in self._sessions.values()))
