"""LLM Factory implementing the Adapter pattern for pluggable LLM providers."""

from __future__ import annotations

import enum
from threading import RLock
from typing import Any, TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from abc import ABC, abstractmethod
from typing import Any, ClassVar

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from dataclasses import dataclass
from langchain_core.messages import BaseMessage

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


class LLMSettings(BaseSettings):
    """Provider configuration sourced from environment / .env file.

    Use :func:`reload_settings` to re-read values at runtime without restarting.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    api_key: SecretStr | None = Field(default=None)
    default_model: str = Field(default="claude-3-5-sonnet-latest")
    base_url: str | None = Field(default=None)

    request_timeout: float = Field(default=60.0)
    max_retries: int = Field(default=2)
    default_temperature: float = Field(default=0.7)
    default_max_tokens: int = Field(default=1024)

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
        self._settings = settings or get_settings()
        self.model = model or self._settings.default_model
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

       


_settings_lock = RLock()
_settings: LLMSettings | None = None

def get_settings() -> LLMSettings:
    """Return the cached settings instance, creating it on first access."""
    global _settings
    with _settings_lock:
        if _settings is None:
            _settings = LLMSettings()
        return _settings


def reload_settings() -> LLMSettings:
    """Re-read environment variables and refresh the cached settings."""
    global _settings
    with _settings_lock:
        _settings = LLMSettings()
        return _settings


