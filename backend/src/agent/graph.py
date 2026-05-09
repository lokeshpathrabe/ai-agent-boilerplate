"""LangChain agent wired with a simple calculator tool."""

from __future__ import annotations


from typing import Any

from langchain.agents import create_agent

from .llm import ProviderNames, init
from .tools.calculator import calculator

def build_agent(
    provider: ProviderNames = ProviderNames.ANTHROPIC,
    model: str | None = None,
    **llm_kwargs: Any,
):
    """Construct an agent that can call the calculator tool."""
    llm = init(provider, model, **llm_kwargs)
    return create_agent(
        model=llm,
        tools=[calculator],
        system_prompt=("You are a helpful assistant that can perform basic arithmetic calculations. "),
    )