"""Tests for creating models and explaining errors."""

import httpx
import pytest
from huggingface_hub.errors import HfHubHTTPError
from langchain_core.messages import HumanMessage
from langchain_huggingface import ChatHuggingFace
from langchain_ollama import ChatOllama
from ollama import ResponseError

from cryptic_clue_solver.config import ModelOption, Settings
from cryptic_clue_solver.llm import (
    ModelUnavailableError,
    create_chat_model,
    explain_model_errors,
)


@pytest.fixture
def local() -> ModelOption:
    """Return a local model option."""
    return ModelOption(
        id="local",
        label="Local",
        provider="ollama",
        name="tiny:1b",
        options={"num_ctx": 2048},
    )


@pytest.fixture
def remote() -> ModelOption:
    """Return a remote model option."""
    return ModelOption(
        id="remote",
        label="Remote",
        provider="huggingface",
        name="org/model",
        options={"max_new_tokens": 100},
    )


def hub_error(status: int) -> HfHubHTTPError:
    """Return a Hugging Face error with a status code."""
    request = httpx.Request("POST", "https://example.com")
    return HfHubHTTPError(
        "failed", response=httpx.Response(status, request=request)
    )


def test_create_local_model(local: ModelOption) -> None:
    """Options and the server address reach the Ollama model."""
    model = create_chat_model(
        local, Settings(_env_file=None, ollama_base_url="http://host:1")
    )
    assert isinstance(model, ChatOllama)
    assert (model.model, model.num_ctx) == ("tiny:1b", 2048)
    assert model.base_url == "http://host:1"


def test_create_remote_model(remote: ModelOption) -> None:
    """The model name and options reach the Hugging Face model."""
    model = create_chat_model(remote, Settings(_env_file=None, hf_token="x"))
    assert isinstance(model, ChatHuggingFace)
    assert (model.model_id, model.max_tokens) == ("org/model", 100)


def test_remote_model_needs_token(remote: ModelOption) -> None:
    """A missing token is explained before any request."""
    settings = Settings(_env_file=None, hf_token=None)
    with pytest.raises(ModelUnavailableError, match="HF_TOKEN"):
        create_chat_model(remote, settings)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (ResponseError("not found", 404), "ollama pull tiny:1b"),
        (ResponseError("no memory", 500), "no memory"),
        (ConnectionError(), "Check that it is running"),
        (httpx.ConnectError("refused"), "Check that it is running"),
    ],
)
def test_local_errors(
    error: Exception, message: str, local: ModelOption
) -> None:
    """Ollama errors say what to do."""
    with pytest.raises(ModelUnavailableError, match=message):
        with explain_model_errors(local):
            raise error


@pytest.mark.parametrize(
    ("status", "message"),
    [(401, "not accepted"), (402, "credit"), (500, "error 500")],
)
def test_remote_errors(
    status: int, message: str, remote: ModelOption
) -> None:
    """Hugging Face errors are explained."""
    with pytest.raises(ModelUnavailableError, match=message):
        with explain_model_errors(remote):
            raise hub_error(status)


def test_other_errors_are_not_hidden(local: ModelOption) -> None:
    """Programming mistakes are not reported as model problems."""
    with pytest.raises(KeyError), explain_model_errors(local):
        raise KeyError("bug")


def test_batch_size_is_sent_to_ollama(local: ModelOption) -> None:
    """The batch size reaches Ollama alongside the usual options."""
    options = local.options | {"num_batch": 128}
    model = create_chat_model(
        local.model_copy(update={"options": options}), Settings(_env_file=None)
    )
    sent = model._chat_params([HumanMessage("Hello")])["options"]
    assert (sent["num_batch"], sent["num_ctx"]) == (128, 2048)
