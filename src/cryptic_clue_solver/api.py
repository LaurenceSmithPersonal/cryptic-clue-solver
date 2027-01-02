"""The web app: a JSON API and the static pages."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib import resources
from typing import Annotated, Any

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from cryptic_clue_solver.config import Settings, load_catalogue
from cryptic_clue_solver.models import Clue
from cryptic_clue_solver.sessions import (
    Session,
    SessionStateError,
    SessionStore,
    SessionView,
    Solver,
)
from cryptic_clue_solver.solver.graph import solve
from cryptic_clue_solver.tools.reference import (
    ClueTypeGuide,
    all_abbreviations,
    all_indicators,
    clue_type_guides,
)

# Far longer than any real answer, but short enough to be harmless.
_LONGEST_ANSWER = 60


class NewSession(BaseModel):
    """A request to solve a clue."""

    clue: str = Field(max_length=300)
    enumeration: str = Field(default="", max_length=30)
    known_letters: str | None = Field(default=None, max_length=150)
    model: str | None = Field(default=None, max_length=50)
    time_limit: int | None = Field(default=None, ge=1)


class KnownLetters(BaseModel):
    """A request to change the known letters."""

    known_letters: str | None = Field(default=None, max_length=150)


class HintRequest(BaseModel):
    """A request to reveal one hint, counting from 1."""

    number: int = Field(ge=1)


class ModelChoice(BaseModel):
    """A model as offered to the user."""

    id: str
    label: str


class Choices(BaseModel):
    """What the user can choose from on the main page."""

    models: list[ModelChoice]
    default_model: str
    default_time_limit: int
    max_time_limit: int


class Reference(BaseModel):
    """The cryptic reference lists."""

    abbreviations: dict[str, list[str]]
    indicators: dict[str, list[str]]


def _invalid(error: ValueError) -> HTTPException:
    """Turn a validation failure into a message for the user."""
    message = str(error)
    if isinstance(error, ValidationError):
        message = error.errors()[0]["msg"].removeprefix("Value error, ")
    return HTTPException(422, message)


def _read_clue(request: NewSession) -> Clue:
    """Create the clue, taking its length from the text if need be.

    Raises:
        HTTPException: If the clue is not valid.
    """
    try:
        if request.enumeration.strip():
            clue = Clue(
                text=request.clue,
                enumeration=request.enumeration,
                known_letters=request.known_letters,
            )
        else:
            clue = Clue.parse(request.clue, request.known_letters)
    except ValueError as error:
        raise _invalid(error) from error
    if clue.length > _LONGEST_ANSWER:
        raise HTTPException(
            422, f"Answers can have up to {_LONGEST_ANSWER} letters"
        )
    return clue


def _find_session(session_id: str, request: Request) -> Session:
    """Return the session named in the address.

    Raises:
        HTTPException: If it does not exist.
    """
    store: SessionStore = request.app.state.store
    try:
        return store.get(session_id)
    except KeyError:
        raise HTTPException(
            404, "This clue is no longer available. Please enter it again."
        ) from None


CurrentSession = Annotated[Session, Depends(_find_session)]


def _add_session_routes(app: FastAPI, settings: Settings) -> None:
    """Add the routes that work on a clue."""

    @app.post("/api/sessions", status_code=201)
    async def create_session(request: NewSession) -> SessionView:
        """Start solving a clue."""
        clue = _read_clue(request)
        limit = request.time_limit or settings.default_time_limit
        if limit > settings.max_time_limit:
            raise HTTPException(
                422,
                f"The time limit can be up to {settings.max_time_limit} "
                "seconds",
            )
        try:
            option = load_catalogue().get(request.model)
        except ValueError as error:
            raise _invalid(error) from error
        session = await app.state.store.create(clue, option, limit)
        return session.view()

    @app.get("/api/sessions/{session_id}")
    async def read_session(session: CurrentSession) -> SessionView:
        """Return the current state."""
        return session.view()

    @app.get(
        "/api/sessions/{session_id}/events",
        response_class=EventSourceResponse,
    )
    async def follow_session(
        session: CurrentSession,
    ) -> AsyncIterator[SessionView]:
        """Stream the state after each change, until solving ends."""
        async for view in session.watch():
            yield view

    @app.post("/api/sessions/{session_id}/cancel")
    async def cancel_session(session: CurrentSession) -> SessionView:
        """Stop solving."""
        await session.cancel()
        return session.view()

    @app.post("/api/sessions/{session_id}/hints")
    async def reveal_hint(
        session: CurrentSession, request: HintRequest
    ) -> SessionView:
        """Reveal the next hint."""
        session.reveal(request.number)
        return session.view()

    @app.put("/api/sessions/{session_id}/known-letters")
    async def update_letters(
        session: CurrentSession, request: KnownLetters
    ) -> SessionView:
        """Change the known letters, solving again if they do not fit."""
        try:
            session.update_known_letters(request.known_letters)
        except ValueError as error:
            raise _invalid(error) from error
        return session.view()


def _add_information_routes(app: FastAPI, settings: Settings) -> None:
    """Add the routes that are the same for every user."""

    @app.get("/api/choices")
    async def choices() -> Choices:
        """Return the models and time limits on offer."""
        catalogue = load_catalogue()
        return Choices(
            models=[
                ModelChoice(id=option.id, label=option.label)
                for option in catalogue.models
            ],
            default_model=catalogue.default,
            default_time_limit=settings.default_time_limit,
            max_time_limit=settings.max_time_limit,
        )

    @app.get("/api/clue-types")
    async def clue_types() -> list[ClueTypeGuide]:
        """Return the explanation of each clue type."""
        return clue_type_guides()

    @app.get("/api/reference")
    async def reference() -> Reference:
        """Return the abbreviations and indicators."""
        return Reference(
            abbreviations=all_abbreviations(), indicators=all_indicators()
        )


def create_app(
    settings: Settings | None = None, solver: Solver = solve
) -> FastAPI:
    """Create the web app.

    Args:
        settings: Settings to use instead of the user's own.
        solver: The function that solves clues.

    Returns:
        The app, ready to be served.
    """
    settings = settings or Settings()
    store = SessionStore(settings, solver)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Stop any solves when the server shuts down."""
        yield
        await store.close()

    app = FastAPI(title="Cryptic Clue Solver", lifespan=lifespan)
    app.state.store = store

    @app.exception_handler(SessionStateError)
    async def explain_state(_: Request, error: Any) -> JSONResponse:
        """Report an action that is not possible at present."""
        return JSONResponse({"detail": str(error)}, status_code=409)

    _add_session_routes(app, settings)
    _add_information_routes(app, settings)
    # Added last, because it answers every address not matched above.
    static = resources.files("cryptic_clue_solver") / "static"
    app.mount("/", StaticFiles(directory=str(static), html=True))
    return app


def main() -> None:
    """Serve the web app to this computer only."""
    settings = Settings()
    uvicorn.run(
        create_app(settings),
        host="127.0.0.1",
        port=settings.web_port,
        # A page left open must not stop the server from closing.
        timeout_graceful_shutdown=2,
    )


if __name__ == "__main__":
    main()
