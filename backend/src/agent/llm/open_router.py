from typing import Any, ClassVar
from src.agent.llm.base_provider import BaseLLMProvider, ProviderNames
from langchain_openrouter import ChatOpenRouter

OPENROUTER_MODELS= {
    "anthropic/claude-sonnet-4.6",
    "anthropic/claude-sonnet-4.5",
    "anthropic/claude-haiku-4.5",
    "anthropic/claude-3.5-sonnet-latest",
    "anthropic/claude-3.5-sonnet-20241022",
    "anthropic/claude-3.5-haiku-latest",
    "anthropic/claude-3.5-haiku-20241022",
    "anthropic/claude-3-opus-latest",
}

class OpenRouterProvider(BaseLLMProvider):
    name: ClassVar[ProviderNames] = ProviderNames.OPENROUTER
    supported_models: ClassVar[set[str]] = set(OPENROUTER_MODELS)
    default_model: ClassVar[str] = "anthropic/claude-3.5-sonnet-latest"

    def create_llm(self, **kwargs: Any) -> Any:
        api_key = self._settings.api_key
        if api_key is None:
            raise RuntimeError(
                "OPENROUTER_API_KEY is not configured. "
                "Set it in the environment or .env file."
            )
        params: dict[str, Any] = {
            "model": self.model,
            "openrouter_api_key": api_key.get_secret_value(),
        }
        params.update(kwargs)

        return ChatOpenRouter(**params)

    def count_tokens(self, text: str) -> int:
        return self.get_cached_llm().get_num_tokens(text)
    
    def invoke(self, messages: list[Any], **kwargs: Any) -> Any:
        return self.get_cached_llm(**kwargs).invoke(messages)
       
