"""Tests for the evaluation script."""

import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest

from cryptic_clue_solver.config import ModelOption, Settings
from cryptic_clue_solver.models import Solution, SolveResult
from evaluation import score


@pytest.fixture
def option() -> ModelOption:
    """Return a model option."""
    return ModelOption(id="m", label="M", provider="huggingface", name="m")


@pytest.fixture
def settings() -> Settings:
    """Return default settings."""
    return Settings(_env_file=None)


@pytest.fixture
def solved(make_solution: Callable[..., Solution]) -> SolveResult:
    """Return a successful result for EARTH."""
    return SolveResult(
        status="solved", solution=make_solution("EARTH"), confidence="high"
    )


@pytest.fixture
def scores(solved: SolveResult) -> list[score.Score]:
    """Return one right, one wrong and one timed out score."""
    common = {"clue": "c", "expected_type": "anagram"}
    return [
        score.Score(expected="EARTH", seconds=2, result=solved, **common),
        score.Score(expected="WORLD", seconds=4, result=solved, **common),
        score.Score(expected="ACHE", seconds=9, error="too slow", **common),
    ]


def test_load_clues(clue_records: list[dict[str, Any]]) -> None:
    """Every clue is loaded with its answer."""
    loaded = score.load_clues()
    assert [k.answer for k in loaded] == [r["answer"] for r in clue_records]


async def test_score_model(
    option: ModelOption,
    settings: Settings,
    solved: SolveResult,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Answers are compared with the known ones."""
    monkeypatch.setattr(score, "solve", AsyncMock(return_value=solved))
    clues = score.load_clues()[:2]
    scores = await score.score_model(option, clues, settings, 5, 2)
    assert [s.correct for s in scores] == [True, False]


async def test_time_limit(
    option: ModelOption,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A slow clue is stopped and recorded."""

    async def slow(*_: object) -> None:
        await asyncio.sleep(30)

    monkeypatch.setattr(score, "solve", slow)
    known = score.load_clues()[0]
    result = await score.score_clue(known, option, settings, 0.01)
    assert not result.correct
    assert "No answer within" in result.error


def test_summarise(scores: list[score.Score]) -> None:
    """The summary counts answers, types, times and confidence."""
    summary = score.summarise("M", scores)
    assert "Correct answers: 1/3" in summary
    assert "Correct clue types: 2/3" in summary
    assert "4s typical, 9s longest" in summary
    assert "High confidence: 1/2 correct" in summary


def test_describe(scores: list[score.Score]) -> None:
    """Each kind of outcome is easy to tell apart."""
    lines = [score.describe(item) for item in scores]
    assert [line[:4] for line in lines] == ["OK  ", "MISS", "FAIL"]


def test_save(
    option: ModelOption,
    scores: list[score.Score],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Full results are written as JSON."""
    monkeypatch.setattr(score, "RESULTS_FOLDER", tmp_path / "results")
    saved = json.loads(score.save(option, scores).read_text())
    assert saved["model"]["id"] == "m"
    assert [s["correct"] for s in saved["scores"]] == [True, False, False]
