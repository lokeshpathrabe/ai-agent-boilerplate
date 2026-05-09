from typing import Any, ClassVar

from langchain_core.messages import BaseMessage
from langchain_ollama import ChatOllama

from src.agent.llm.base_provider import BaseLLMProvider, ProviderNames

# Ollama runs locally, so all models have zero per-token cost. Listed models are
# common defaults; any model pulled via `ollama pull <name>` can be added here.
OLLAMA_PRICING: dict[str, tuple[float, float]] = {
    "llama3.2": (0.0, 0.0),
    "llama3.2:1b": (0.0, 0.0),
    "llama3.2:3b": (0.0, 0.0),
    "llama3.1": (0.0, 0.0),
    "llama3.1:8b": (0.0, 0.0),
    "llama3.1:70b": (0.0, 0.0),
    "llama3": (0.0, 0.0),
    "mistral": (0.0, 0.0),
    "mistral-nemo": (0.0, 0.0),
    "qwen2.5": (0.0, 0.0),
    "qwen2.5-coder": (0.0, 0.0),
    "gemma2": (0.0, 0.0),
    "gemma3": (0.0, 0.0),
    "phi3": (0.0, 0.0),
    "phi4": (0.0, 0.0),
    "deepseek-r1": (0.0, 0.0),
    "codellama": (0.0, 0.0),
}

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"

SUPPORTED_OLLAMA_MODELS = (
    "llama3.2",
    "gemma3:4b",
)


class OllamaProvider(BaseLLMProvider):
    """Adapter for locally-hosted models served by Ollama via ``langchain_ollama``."""

    name: ClassVar[ProviderNames] = ProviderNames.OLLAMA
    pricing: ClassVar[dict[str, tuple[float, float]]] = OLLAMA_PRICING
    supported_models: ClassVar[set[str]] = set(SUPPORTED_OLLAMA_MODELS)
    default_model: ClassVar[str] = "llama3.2"

    def create_llm(self, **kwargs: Any) -> ChatOllama:
        params: dict[str, Any] = {
            "model": self.model,
            "base_url": self._settings.base_url or DEFAULT_OLLAMA_BASE_URL,
            "temperature": self._settings.default_temperature,
            "num_predict": self._settings.default_max_tokens,
            "client_kwargs": {"timeout": self._settings.request_timeout},
        }
        params.update(kwargs)

        return ChatOllama(**params)

    def count_tokens(self, text: str) -> int:
        return self.get_cached_llm().get_num_tokens(text)

    def invoke(self, messages: list[BaseMessage], **kwargs: Any) -> BaseMessage:
        return self.get_cached_llm(**kwargs).invoke(messages)
