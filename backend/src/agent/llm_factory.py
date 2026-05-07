"""LLM Factory implementing the Adapter pattern for pluggable LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import enum
from threading import RLock
from typing import Any, ClassVar

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


# --------------------------------------------------------------------------- #
# Settings — provider configuration with hot-reload support                   #
# --------------------------------------------------------------------------- #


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

    anthropic_api_key: SecretStr | None = Field(default=None)
    anthropic_default_model: str = Field(default="claude-3-5-sonnet-latest")
    anthropic_base_url: str | None = Field(default=None)

    request_timeout: float = Field(default=60.0)
    max_retries: int = Field(default=2)
    default_temperature: float = Field(default=0.7)
    default_max_tokens: int = Field(default=1024)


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


# Per-million-token pricing in USD (input, output). Update as Anthropic pricing
# evolves; this is the source of truth for cost-tracking estimates.
ANTHROPIC_PRICING: dict[str, tuple[float, float]] = {
    "claude-opus-4-6": (15.00, 75.00),
    "claude-sonnet-4-5": (3.00, 15.00),
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-3-5-sonnet-latest": (3.00, 15.00),
    "claude-3-5-sonnet-20241022": (3.00, 15.00),
    "claude-3-5-haiku-latest": (0.80, 4.00),
    "claude-3-5-haiku-20241022": (0.80, 4.00),
    "claude-3-opus-latest": (15.00, 75.00),
    "claude-3-opus-20240229": (15.00, 75.00),
    "claude-3-sonnet-20240229": (3.00, 15.00),
    "claude-3-haiku-20240307": (0.25, 1.25),
}


# --------------------------------------------------------------------------- #
# Base provider                                                               #
# --------------------------------------------------------------------------- #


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

    def __init__(self, settings: LLMSettings | None = None) -> None:
        self._settings = settings or get_settings()

    # -- subclass contract -------------------------------------------------- #

    @abstractmethod
    def create_llm(
        self, model: str | None = None, **kwargs: Any
    ) -> BaseChatModel:
        """Return an initialized LangChain chat model for ``model``."""

    @abstractmethod
    def count_tokens(self, text: str, model: str | None = None) -> int:
        """Return the number of tokens ``text`` represents for ``model``."""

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


# --------------------------------------------------------------------------- #
# Anthropic provider                                                          #
# --------------------------------------------------------------------------- #

class ProviderNames(enum.Enum):
    ANTHROPIC = "anthropic"


class AnthropicProvider(BaseLLMProvider):
    """Adapter for Anthropic Claude models via ``langchain_anthropic``."""

    name: ClassVar[ProviderNames] = ProviderNames.ANTHROPIC
    pricing: ClassVar[dict[str, tuple[float, float]]] = ANTHROPIC_PRICING

    def __init__(self, settings: LLMSettings | None = None) -> None:
        super().__init__(settings)
        # Cache built clients per (model, frozenset(kwargs)) for token counting.
        self._client_cache: dict[str, ChatAnthropic] = {}

    # -- BaseLLMProvider ---------------------------------------------------- #

    def create_llm(
        self, model: str | None = None, **kwargs: Any
    ) -> ChatAnthropic:
        resolved_model = model or self._settings.anthropic_default_model
        if resolved_model not in self.pricing:
            raise ValueError(
                f"Unknown Anthropic model {resolved_model!r}. "
                f"Known: {sorted(self.pricing)}"
            )
        if self._settings.anthropic_api_key is None:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not configured. "
                "Set it in the environment or .env file."
            )

        params: dict[str, Any] = {
            "model": resolved_model,
            "anthropic_api_key": self._settings.anthropic_api_key.get_secret_value(),
            "timeout": self._settings.request_timeout,
            "max_retries": self._settings.max_retries,
            "temperature": self._settings.default_temperature,
            "max_tokens": self._settings.default_max_tokens,
        }
        if self._settings.anthropic_base_url:
            params["anthropic_api_url"] = self._settings.anthropic_base_url
        params.update(kwargs)

        return ChatAnthropic(**params)

    def count_tokens(self, text: str, model: str | None = None) -> int:
        resolved_model = model or self._settings.anthropic_default_model
        client = self._client_cache.get(resolved_model)
        if client is None:
            client = self.create_llm(resolved_model)
            self._client_cache[resolved_model] = client
        return client.get_num_tokens(text)


# --------------------------------------------------------------------------- #
# Provider registry & factory entry points                                    #
# --------------------------------------------------------------------------- #


_PROVIDERS: dict[ProviderNames, type[BaseLLMProvider]] = {
    ProviderNames.ANTHROPIC: AnthropicProvider,
}

def get_provider(provider_name: ProviderNames) -> BaseLLMProvider:
    """Instantiate the provider registered under ``provider_name``."""
    cls = _PROVIDERS.get(provider_name)
    if cls is None:
        raise ValueError(
            f"Unknown LLM provider {provider_name!r}. "
            f"Registered: {sorted([v.value for v in _PROVIDERS])}"
        )
    return cls()


def create_llm(
    provider_name: ProviderNames, model: str | None = None, **kwargs: Any
) -> BaseChatModel:
    """Build a chat model from the named provider.

    Args:
        provider_name: Registered provider key (e.g. ``"anthropic"``).
        model: Provider-specific model identifier; falls back to provider default.
        **kwargs: Forwarded to the underlying LangChain chat model constructor.
    """
    return get_provider(provider_name).create_llm(model, **kwargs)


def list_available_models(provider: ProviderNames | None = None) -> dict[str, list[str]]:
    """List supported model identifiers, optionally filtered to one provider."""
    if provider is not None:
        return {provider.value: list(get_provider(provider).available_models)}
    return {
        name.value: list(cls.pricing.keys())  # avoids needing to instantiate
        for name, cls in _PROVIDERS.items()
    }
