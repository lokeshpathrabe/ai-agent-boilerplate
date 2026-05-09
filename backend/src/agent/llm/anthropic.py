from langchain_anthropic import ChatAnthropic
from typing import Any, ClassVar
from src.agent.llm.base_provider import BaseLLMProvider, ProviderNames
from langchain_core.messages import BaseMessage

# Per-million-token pricing in USD (input, output). Update as Anthropic pricing
# evolves; this is the source of truth for cost-tracking estimates.
ANTHROPIC_PRICING: dict[str, tuple[float, float]] = {
    "claude-opus-4-6": (15.00, 75.00),
    "claude-sonnet-4-5": (3.00, 15.00),
    "claude-haiku-4-5": (1.00, 5.00)
}


SUPPORTED_ANTHROPIC_MODELS = [
        "claude-opus-4-6",
        "claude-sonnet-4-5",
        "claude-haiku-4-5",
    ]


class AnthropicProvider(BaseLLMProvider):
    """Adapter for Anthropic Claude models via ``langchain_anthropic``."""

    name: ClassVar[ProviderNames] = ProviderNames.ANTHROPIC
    pricing: ClassVar[dict[str, tuple[float, float]]] = ANTHROPIC_PRICING
    supported_models: ClassVar[set[str]] = set(SUPPORTED_ANTHROPIC_MODELS)
    default_model: ClassVar[str] = "claude-haiku-4-5"

    def create_llm(self, **kwargs: Any) -> ChatAnthropic:
        api_key = self._settings.api_key
        if api_key is None:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not configured. "
                "Set it in the environment or .env file."
            )
        params: dict[str, Any] = {
            "model": self.model,
            "anthropic_api_key": api_key.get_secret_value(),
            "timeout": self._settings.request_timeout,
            "max_retries": self._settings.max_retries,
            "temperature": self._settings.default_temperature,
            "max_tokens": self._settings.default_max_tokens,
        }
        if self._settings.base_url:
            params["anthropic_api_url"] = self._settings.base_url
        params.update(kwargs)

        return ChatAnthropic(**params)

    def count_tokens(self, text: str) -> int:
        return self.get_cached_llm().get_num_tokens(text)

    def invoke(self, messages: list[BaseMessage], **kwargs: Any) -> BaseMessage:
        return self.get_cached_llm(**kwargs).invoke(messages)
