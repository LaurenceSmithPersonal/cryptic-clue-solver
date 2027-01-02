"""Create chat models and explain their errors."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import httpx
from huggingface_hub.errors import HfHubHTTPError, InferenceTimeoutError
from langchain_core.language_models import BaseChatModel
from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from langchain_ollama import ChatOllama
from ollama import ResponseError

from cryptic_clue_solver.config import ModelOption, Settings


class ModelUnavailableError(RuntimeError):
    """Raised with a message for the user when a model cannot be used."""


class BatchedChatOllama(ChatOllama):
    """An Ollama model whose prompt batch size can be set.

    Ollama only notices a cancelled request between batches. Its default size
    can take half a minute on a processor, during which cancelling appears to
    do nothing. ChatOllama has no setting for this.

    Attributes:
        num_batch: Prompt tokens to process at a time.
    """

    num_batch: int | None = None

    def _chat_params(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        """Add the batch size to the request."""
        params = super()._chat_params(*args, **kwargs)
        if self.num_batch is not None:
            params["options"]["num_batch"] = self.num_batch
        return params


def create_chat_model(
    option: ModelOption, settings: Settings
) -> BaseChatModel:
    """Create the LangChain model for a configured option.

    Args:
        option: The model to create.
        settings: Settings holding the server address and token.

    Returns:
        A chat model. No request is made until it is used.

    Raises:
        ModelUnavailableError: If a remote model is chosen without a token.
    """
    if option.provider == "ollama":
        return BatchedChatOllama(
            model=option.name,
            base_url=settings.ollama_base_url,
            **option.options,
        )
    if settings.hf_token is None or not settings.hf_token.get_secret_value():
        raise ModelUnavailableError(
            f"{option.label} needs a Hugging Face token. Set HF_TOKEN in "
            "~/.config/cryptic-clue-solver/.env"
        )
    return ChatHuggingFace(
        llm=HuggingFaceEndpoint(
            repo_id=option.name,
            provider="auto",
            task="conversational",
            huggingfacehub_api_token=settings.hf_token.get_secret_value(),
            **option.options,
        )
    )


def _explain_status(option: ModelOption, status: int | None) -> str:
    """Describe an error response from Hugging Face."""
    reasons = {
        401: "the Hugging Face token was not accepted",
        402: "the Hugging Face account has run out of credit",
        403: "the token does not have permission to use Inference Providers",
        404: "no provider is currently offering it",
        429: "too many requests were made; try again shortly",
    }
    reason = reasons.get(status, f"the service returned error {status}")
    return f"{option.label} is unavailable: {reason}."


@contextmanager
def explain_model_errors(option: ModelOption) -> Iterator[None]:
    """Turn service errors into messages that a user can act on.

    Args:
        option: The model being used.

    Yields:
        Nothing.

    Raises:
        ModelUnavailableError: If the service fails inside the block.
    """
    try:
        yield
    except ResponseError as error:
        if error.status_code == 404:
            message = (
                f"{option.label} is not downloaded. "
                f"Run: ollama pull {option.name}"
            )
        else:
            message = f"Ollama could not run {option.label}: {error.error}"
        raise ModelUnavailableError(message) from error
    except HfHubHTTPError as error:
        response = error.response
        # A failed response counts as false in some libraries.
        status = None if response is None else response.status_code
        raise ModelUnavailableError(
            _explain_status(option, status)
        ) from error
    except (
        ConnectionError,
        httpx.TransportError,
        InferenceTimeoutError,
    ) as error:
        service = (
            "Ollama. Check that it is running"
            if option.provider == "ollama"
            else "Hugging Face. Check your internet connection"
        )
        raise ModelUnavailableError(f"Could not reach {service}.") from error
