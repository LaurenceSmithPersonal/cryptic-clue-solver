"""Tests for the web API."""

import asyncio
import json
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from cryptic_clue_solver.api import create_app
from cryptic_clue_solver.config import Settings
from cryptic_clue_solver.models import Clue, Solution, SolveResult

REQUEST = {"clue": "Broken heart on our planet", "enumeration": "5"}


@pytest.fixture
def client(make_solution: Callable[..., Solution]) -> Iterator[TestClient]:
    """Return a client whose solver knows two clues.

    Any other clue takes too long to solve.
    """
    answers = {"Broken": "EARTH", "Pain": "ACHE"}

    async def solver(clue: Clue, *_: Any, **__: Any) -> SolveResult:
        answer = answers.get(clue.text.split()[0])
        if answer is None:
            await asyncio.sleep(30)
        return SolveResult(
            status="solved", solution=make_solution(answer), confidence="high"
        )

    with TestClient(create_app(Settings(_env_file=None), solver)) as opened:
        yield opened


def start(client: TestClient, **changes: Any) -> dict[str, Any]:
    """Create a session and follow it to the end."""
    created = client.post("/api/sessions", json=REQUEST | changes)
    assert created.status_code == 201, created.text
    events = client.get(f"/api/sessions/{created.json()['id']}/events")
    lines = [x for x in events.text.splitlines() if x.startswith("data: ")]
    return json.loads(lines[-1].removeprefix("data: "))


def test_clue_to_answer(client: TestClient) -> None:
    """No response holds anything that has not been revealed."""
    view = start(client)
    path = f"/api/sessions/{view['id']}"
    assert view["status"] == "ready"
    assert view["next_hint"] == "Clue type"
    for number in range(1, 5):
        response = client.post(f"{path}/hints", json={"number": number})
        assert len(response.json()["hints"]) == number
        assert "EARTH" not in response.text.upper()
        assert "EARTH" not in client.get(path).text.upper()
    response = client.post(f"{path}/hints", json={"number": 5})
    assert "EARTH" in response.json()["hints"][-1]["text"]


def test_unrevealed_hints_are_not_sent(client: TestClient) -> None:
    """Even the clue type stays hidden at first."""
    view = start(client)
    path = f"/api/sessions/{view['id']}"
    assert "anagram" not in json.dumps(view).lower()
    assert client.post(f"{path}/hints", json={"number": 5}).status_code == 409
    assert "anagram" not in client.get(path).text.lower()


def test_sessions_are_separate(client: TestClient) -> None:
    """Revealing a hint affects one session only."""
    first = start(client)
    second = start(client, clue="Pain felt by some teachers", enumeration="4")
    client.post(f"/api/sessions/{first['id']}/hints", json={"number": 1})
    other = client.get(f"/api/sessions/{second['id']}").json()
    assert other["hints"] == []
    assert other["clue"].startswith("Pain")


def test_cancel(client: TestClient) -> None:
    """A slow solve can be cancelled."""
    created = client.post("/api/sessions", json=REQUEST | {"clue": "Slow"})
    assert created.json()["status"] == "solving"
    path = f"/api/sessions/{created.json()['id']}"
    assert client.post(f"{path}/cancel").json()["status"] == "cancelled"


def test_time_limit(client: TestClient) -> None:
    """A slow solve stops at the user's limit."""
    view = start(client, clue="Slow", time_limit=1)
    assert view["status"] == "timed_out"


def test_known_letters(client: TestClient) -> None:
    """Letters can be updated, and mistakes are explained."""
    path = f"/api/sessions/{start(client)['id']}/known-letters"
    view = client.put(path, json={"known_letters": "e???h"}).json()
    assert (view["status"], view["known_letters"]) == ("ready", "E___H")
    response = client.put(path, json={"known_letters": "E_"})
    assert response.status_code == 422
    assert "cover 2 squares" in response.json()["detail"]


def test_length_can_be_in_the_clue(client: TestClient) -> None:
    """A clue pasted with its letter count is understood."""
    view = start(client, clue="Broken heart on our planet (5)", enumeration="")
    assert view["clue"] == "Broken heart on our planet (5)"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"enumeration": ""}, "letter count in brackets"),
        ({"enumeration": "five"}, "should look like"),
        ({"enumeration": "999999999"}, "up to 60 letters"),
        ({"model": "missing"}, "Unknown model"),
        ({"time_limit": 999999}, "up to 1800 seconds"),
    ],
)
def test_invalid_requests(
    client: TestClient, changes: dict[str, Any], message: str
) -> None:
    """Mistakes are explained in one sentence."""
    response = client.post("/api/sessions", json=REQUEST | changes)
    assert response.status_code == 422
    assert message in response.json()["detail"]


def test_unknown_session(client: TestClient) -> None:
    """A lost session is explained."""
    response = client.get("/api/sessions/missing/events")
    assert response.status_code == 404
    assert "no longer available" in response.json()["detail"]


def test_choices_hide_configuration(client: TestClient) -> None:
    """Only names are sent, not how each model is set up."""
    choices = client.get("/api/choices").json()
    ids = [model["id"] for model in choices["models"]]
    assert choices["default_model"] in ids
    assert set(choices["models"][0]) == {"id", "label"}


def test_information(client: TestClient) -> None:
    """The reference pages have their data."""
    assert len(client.get("/api/clue-types").json()) == 9
    lists = client.get("/api/reference").json()
    assert "TAR" in lists["abbreviations"]["sailor"]
    assert "broken" in lists["indicators"]["anagram"]


@pytest.mark.parametrize("page", ["", "clue-types.html", "reference.html"])
def test_pages_are_served(client: TestClient, page: str) -> None:
    """Each page loads."""
    response = client.get(f"/{page}")
    assert response.status_code == 200
    assert "<main>" in response.text
