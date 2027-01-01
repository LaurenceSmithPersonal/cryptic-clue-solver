"""Tests for settings and the model list."""

from pathlib import Path

import pytest

from cryptic_clue_solver.config import (
    ENV_FILE,
    ModelCatalogue,
    ModelOption,
    Settings,
    load_catalogue,
)


@pytest.fixture
def catalogue() -> ModelCatalogue:
    """Return a small model list."""
    return ModelCatalogue(
        default="first",
        models=[
            ModelOption(id=name, label=name, provider="ollama", name=name)
            for name in ("first", "second")
        ],
    )


def test_settings_load_from_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Values come from the file, and unrelated keys are ignored."""
    monkeypatch.delenv("HF_TOKEN", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("HF_TOKEN=abc\nLANGFUSE_BASE_URL=x\n")
    settings = Settings(_env_file=env_file)
    assert settings.hf_token.get_secret_value() == "abc"


def test_environment_overrides_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An environment variable takes priority over the file."""
    env_file = tmp_path / ".env"
    env_file.write_text("MAX_ATTEMPTS=2\n")
    monkeypatch.setenv("MAX_ATTEMPTS", "5")
    assert Settings(_env_file=env_file).max_attempts == 5


def test_token_is_not_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    """Printing the settings does not reveal the token."""
    monkeypatch.setenv("HF_TOKEN", "very-secret")
    assert "very-secret" not in repr(Settings(_env_file=None))


def test_env_file_is_outside_project() -> None:
    """The real settings file is in the user's configuration folder."""
    assert ENV_FILE.parent == Path.home() / ".config/cryptic-clue-solver"


def test_get_model(catalogue: ModelCatalogue) -> None:
    """Models are found by id, with a default."""
    assert catalogue.get("second").id == "second"
    assert catalogue.get().id == "first"


def test_get_unknown_model(catalogue: ModelCatalogue) -> None:
    """An unknown id gives an error listing the choices."""
    with pytest.raises(ValueError, match="first, second"):
        catalogue.get("third")


def test_supplied_catalogue_is_valid() -> None:
    """The real list has a valid default and both providers."""
    supplied = load_catalogue()
    assert supplied.get().provider == "ollama"
    assert {m.provider for m in supplied.models} == {"ollama", "huggingface"}
