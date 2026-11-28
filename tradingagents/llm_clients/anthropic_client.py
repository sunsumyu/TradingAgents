import re
from typing import Any

from langchain_anthropic import ChatAnthropic

from .base_client import (
    BaseLLMClient,
    normalize_content,
    resolve_model_name,
    warn_if_truncated,
)
from .validators import validate_model

_PASSTHROUGH_KWARGS = (
    "timeout", "max_retries", "api_key", "max_tokens", "temperature",
    "callbacks", "http_client", "http_async_client", "effort",
)

# Anthropic's extended-thinking ``effort`` parameter is accepted by Opus 4.5+,
# Sonnet 4.6+, and the Claude 5 family (Sonnet 5, Fable 5). Sonnet 4.5 and any
# Haiku version 400 with ``"This model does not support the effort parameter"``
# (#831). Versions may be dotted (``opus-4-8``) or single-number (``sonnet-5``,
# ``fable-5``); the per-family minimum below is forward-compatible.
_EFFORT_EXACT = {
    "claude-mythos-preview",  # non-standard preview name; effort-capable
    "claude-mythos-5",        # Fable 5 twin (Project Glasswing); effort-capable
}
_EFFORT_MODEL = re.compile(r"^claude-(opus|sonnet|fable)-(\d+)(?:-(\d+))?$")
_EFFORT_MIN_VERSION = {"opus": (4, 5), "sonnet": (4, 6), "fable": (5, 0)}


def _supports_effort(model: str) -> bool:
    """Whether Anthropic accepts the ``effort`` parameter for this model."""
    model_lc = model.lower()
    if model_lc in _EFFORT_EXACT:
        return True
    match = _EFFORT_MODEL.match(model_lc)
    if not match:
        return False
    family = match.group(1)
    major = int(match.group(2))
    minor = int(match.group(3)) if match.group(3) else 0
    return (major, minor) >= _EFFORT_MIN_VERSION[family]


class NormalizedChatAnthropic(ChatAnthropic):
    """ChatAnthropic with normalized content output.

    Claude models with extended thinking or tool use return content as a
    list of typed blocks. This normalizes to string for consistent
    downstream handling.
    """

    def invoke(self, input, config=None, **kwargs):
        response = super().invoke(input, config, **kwargs)
        warn_if_truncated(response, resolve_model_name(self))
        return normalize_content(response)


class AnthropicClient(BaseLLMClient):
    """Client for Anthropic Claude models."""

    def __init__(self, model: str, base_url: str | None = None, **kwargs):
        super().__init__(model, base_url, **kwargs)

    # Default per-request timeout (seconds) — prevents indefinite hangs
    # when the upstream provider is unresponsive.
    _DEFAULT_TIMEOUT = 120

    # Default number of retries for transient network errors (e.g. chunked
    # read failures when the LLM server closes the connection prematurely).
    _DEFAULT_MAX_RETRIES = 3

    def get_llm(self) -> Any:
        """Return configured ChatAnthropic instance."""
        self.warn_if_unknown_model()
        llm_kwargs = {"model": self.model}

        if self.base_url:
            clean_url = self.base_url.strip()
            clean_url = re.sub(r"/(?:chat/)?completions/?$", "", clean_url, flags=re.IGNORECASE)
            clean_url = re.sub(r"/messages/?$", "", clean_url, flags=re.IGNORECASE).rstrip("/")
            # Anthropic SDK automatically appends /v1/messages to base_url.
            # If base_url ends in /v1, the SDK would request /v1/v1/messages -> 404.
            clean_url = re.sub(r"/v1/?$", "", clean_url, flags=re.IGNORECASE).rstrip("/")
            llm_kwargs["base_url"] = clean_url

        for key in _PASSTHROUGH_KWARGS:
            if key not in self.kwargs:
                continue
            if key == "effort" and not _supports_effort(self.model):
                continue
            llm_kwargs[key] = self.kwargs[key]

        # Ensure a timeout is always set to prevent indefinite hangs
        if "timeout" not in llm_kwargs:
            llm_kwargs["timeout"] = self._DEFAULT_TIMEOUT

        # Enable retries for transient network errors (chunked read failures,
        # connection resets, etc.) which are common with Chinese LLM providers.
        if "max_retries" not in llm_kwargs:
            llm_kwargs["max_retries"] = self._DEFAULT_MAX_RETRIES

        # Streaming is disabled by default because some proxies (e.g. Chinese
        # reverse proxies for Anthropic) drop the connection during large chunked
        # responses, causing "incomplete chunked read" errors. Non-streaming
        # mode sends the full response in one body, which is more reliable.
        llm_kwargs.setdefault("streaming", False)

        return NormalizedChatAnthropic(**llm_kwargs)

    def validate_model(self) -> bool:
        """Validate model for Anthropic."""
        return validate_model("anthropic", self.model)
