from typing import Any
from .anthropic import AnthropicProvider
from .open_router import OpenRouterProvider
from .ollama import OllamaProvider

from src.agent.llm.base_provider import BaseLLMProvider, ProviderNames
from langchain_core.language_models.chat_models import BaseChatModel

_PROVIDERS: dict[ProviderNames, type[BaseLLMProvider]] = {
    ProviderNames.ANTHROPIC: AnthropicProvider,
    ProviderNames.OLLAMA: OllamaProvider,
    ProviderNames.OPENROUTER: OpenRouterProvider,
}

def get_provider(
    provider_name: ProviderNames, model: str | None = None
) -> BaseLLMProvider:
    """Instantiate the provider registered under ``provider_name`` for ``model``."""
    cls = _PROVIDERS.get(provider_name)
    if cls is None:
        raise ValueError(
            f"Unknown LLM provider {provider_name!r}. "
            f"Registered: {sorted([v.value for v in _PROVIDERS])}"
        )
    return cls(model=model)

def init(
    provider_name: ProviderNames, model: str | None = None, **kwargs: Any
) -> BaseChatModel:
    """Build a chat model from the named provider.

    Args:
        provider_name: Registered provider key (e.g. ``"anthropic"``).
        model: Provider-specific model identifier; falls back to provider default.
        **kwargs: Forwarded to the underlying LangChain chat model constructor.
    """
    return get_provider(provider_name, model).create_llm(**kwargs)


def list_available_models(provider: ProviderNames | None = None) -> dict[str, list[str]]:
    """List supported model identifiers, optionally filtered to one provider."""
    if provider is not None:
        return {provider.value: list(get_provider(provider).available_models)}
    return {
        name.value: list(cls.pricing.keys())  # avoids needing to instantiate
        for name, cls in _PROVIDERS.items()
    }