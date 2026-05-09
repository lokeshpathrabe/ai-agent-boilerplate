"""LLM Factory implementing the Adapter pattern for pluggable LLM providers."""

from __future__ import annotations

import enum
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, TypeVar

from dotenv import dotenv_values
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage
from pydantic import BaseModel, Field, SecretStr

ChatModelT = TypeVar("ChatModelT", bound=BaseChatModel)


class ProviderNames(enum.Enum):
    ANTHROPIC = "anthropic"
    OPENROUTER = "open_router"
    OLLAMA = "ollama"


# --------------------------------------------------------------------------- #
# Usage / cost tracking                                                       #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class UsageReport:
    """Token usage and resulting cost for a single LLM interaction."""

    provider: ProviderNames
    model: str
    input_tokens: int
    output_tokens: int
    input_cost_usd: float
    output_cost_usd: float

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @property
    def total_cost_usd(self) -> float:
        return self.input_cost_usd + self.output_cost_usd


_ENV_FILE = Path(".env")


def _read_provider_env(provider: ProviderNames, fields: list[str]) -> dict[str, str]:
    """Read provider-prefixed values from process env, falling back to ``.env``.

    Variables are looked up as ``<PROVIDER>_<FIELD>`` in upper case, e.g.
    ``ANTHROPIC_API_KEY`` for ``ProviderNames.ANTHROPIC`` field ``api_key``.
    """
    prefix = f"{provider.name}_"
    file_values = dotenv_values(_ENV_FILE) if _ENV_FILE.exists() else {}
    out: dict[str, str] = {}
    for field in fields:
        env_name = (prefix + field).upper()
        value = os.environ.get(env_name)
        if value is None:
            value = file_values.get(env_name)
        if value is not None:
            out[field] = value
    return out


class LLMSettings(BaseModel):
    """Provider configuration with sensible defaults.

    Values are populated by :meth:`from_env` using a provider-prefixed env
    pattern (e.g. ``ANTHROPIC_API_KEY``, ``OLLAMA_BASE_URL``). Fields fall
    back to the defaults declared here when the corresponding env var is
    unset. An instance can also be constructed explicitly and passed to a
    provider's constructor to override env-derived values.
    """

    api_key: SecretStr | None = Field(default=None)
    default_model: str | None = Field(default=None)
    base_url: str | None = Field(default=None)

    request_timeout: float = Field(default=60.0)
    max_retries: int = Field(default=2)
    default_temperature: float = Field(default=0.7)
    default_max_tokens: int = Field(default=1024)

    @classmethod
    def from_env(cls, provider: ProviderNames) -> "LLMSettings":
        values = _read_provider_env(provider, list(cls.model_fields.keys()))
        return cls(**values)


class BaseLLMProvider(ABC):
    """Adapter interface for LLM providers.

    A provider knows how to:
      - construct a ready-to-use LangChain chat model (`create_llm`)
      - count tokens for a given model and text (`count_tokens`)
      - compute cost given token counts (`estimate_cost`)
      - list the model identifiers it supports (`available_models`)
    """

    name: ClassVar[ProviderNames]
    pricing: ClassVar[dict[str, tuple[float, float]]]
    supported_models: ClassVar[set[str]]
    default_model: ClassVar[str]

    def __init__(
        self,
        model: str | None = None,
        settings: LLMSettings | None = None,
    ) -> None:
        self._settings = (
            settings if settings is not None else LLMSettings.from_env(self.name)
        )
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"seetings from env {LLMSettings.from_env(self.name).dict(exclude={'api_key'})}")
        logger.info(f"Initialized {self.name.value} provider with settings: {self._settings} and default model {self.default_model}")
        self.model = model or self.default_model or self._settings.default_model
        self.client_cache: dict[str, BaseChatModel] = {}

        if self.model not in self.supported_models:
            raise ValueError(
                f"Unknown {self.name.value} model {self.model!r}. "
                f"Known: {sorted(self.supported_models)}"
            )

    # -- subclass contract -------------------------------------------------- #

    @abstractmethod
    def create_llm(self, **kwargs: Any) -> BaseChatModel:
        """Return an initialized LangChain chat model for this provider's model."""

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """Return the number of tokens ``text`` represents for this provider's model."""

    @abstractmethod
    def invoke(self, messages: list[BaseMessage], **kwargs: Any) -> BaseMessage:
        """Convenience method to synchronously invoke the provider's chat model."""

    def get_cached_llm(self, **kwargs: Any) -> BaseChatModel:
        cache_key = str(sorted(kwargs.items()))
        client = self.client_cache.get(cache_key)
        if client is None:
            client = self.create_llm(**kwargs)
            self.client_cache[cache_key] = client
        return client

    # -- shared helpers ----------------------------------------------------- #

    @property
    def available_models(self) -> tuple[str, ...]:
        return tuple(self.pricing.keys())

    def estimate_cost(
        self, model: str, input_tokens: int, output_tokens: int
    ) -> UsageReport:
        """Compute a :class:`UsageReport` for the given token counts."""
        if model not in self.pricing:
            raise ValueError(
                f"No pricing for model {model!r} on provider {self.name!r}"
            )
        in_per_mtok, out_per_mtok = self.pricing[model]
        return UsageReport(
            provider=self.name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            input_cost_usd=input_tokens / 1_000_000 * in_per_mtok,
            output_cost_usd=output_tokens / 1_000_000 * out_per_mtok,
        )
