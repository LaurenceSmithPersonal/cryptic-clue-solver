"""Application settings and the list of available models."""

import tomllib
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path.home() / ".config" / "cryptic-clue-solver" / ".env"


class Settings(BaseSettings):
    """Settings from environment variables or the user's .env file.

    The .env file is kept outside the project so that keys cannot be
    committed by accident. Environment variables take priority over it.

    Attributes:
        hf_token: Hugging Face access token, needed for remote models.
        ollama_base_url: Address of the Ollama server.
        max_attempts: Solutions the solver may submit for one clue.
        max_model_calls: Model requests the solver may make for one clue.
        default_time_limit: Seconds allowed for a solve unless the user
            chooses otherwise.
        max_time_limit: The longest time limit that a user may choose.
        web_port: Port for the web app.
    """

    model_config = SettingsConfigDict(
        env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore"
    )

    hf_token: SecretStr | None = None
    ollama_base_url: str = "http://localhost:11434"
    max_attempts: int = Field(default=3, ge=1)
    max_model_calls: int = Field(default=10, ge=1)
    default_time_limit: int = Field(default=300, ge=1)
    max_time_limit: int = Field(default=1800, ge=1)
    web_port: int = Field(default=8000, ge=1, le=65535)


class ModelOption(BaseModel):
    """A model the user can choose.

    Attributes:
        id: Short name used to select the model.
        label: Name shown to the user.
        provider: Service that runs the model.
        name: The provider's own name for the model.
        options: Extra arguments for the LangChain model class.
    """

    id: str
    label: str
    provider: Literal["ollama", "huggingface"]
    name: str
    options: dict[str, Any] = Field(default_factory=dict)


class ModelCatalogue(BaseModel):
    """The configured models and which one is the default."""

    default: str
    models: list[ModelOption]

    def get(self, model_id: str | None = None) -> ModelOption:
        """Find a model by its id.

        Args:
            model_id: The model's id, or None for the default model.

        Returns:
            The matching model.

        Raises:
            ValueError: If no model has that id.
        """
        wanted = model_id or self.default
        for option in self.models:
            if option.id == wanted:
                return option
        known = ", ".join(option.id for option in self.models)
        raise ValueError(f"Unknown model '{wanted}'. Choose from: {known}")


@lru_cache
def load_catalogue() -> ModelCatalogue:
    """Read the model list from the package data."""
    source = resources.files("cryptic_clue_solver") / "data/models.toml"
    return ModelCatalogue.model_validate(
        tomllib.loads(source.read_text(encoding="utf-8"))
    )
