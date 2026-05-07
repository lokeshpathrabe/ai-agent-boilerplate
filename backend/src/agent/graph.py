"""LangChain agent wired with a simple calculator tool."""

from __future__ import annotations

import ast
import operator as op
from typing import Any

from langchain.agents import create_agent
from langchain_core.tools import tool

from .llm_factory import ProviderNames, create_llm


_ALLOWED_BIN_OPS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.FloorDiv: op.floordiv,
    ast.Mod: op.mod,
    ast.Pow: op.pow,
}

_ALLOWED_UNARY_OPS = {
    ast.UAdd: op.pos,
    ast.USub: op.neg,
}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BIN_OPS:
        return _ALLOWED_BIN_OPS[type(node.op)](
            _safe_eval(node.left), _safe_eval(node.right)
        )
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARY_OPS:
        return _ALLOWED_UNARY_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError(f"Unsupported expression element: {ast.dump(node)}")


@tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression.

    Supports +, -, *, /, //, %, ** and parentheses over numeric literals.
    Example inputs: "2 + 2", "(3.5 * 4) ** 2", "-7 % 3".
    """
    try:
        tree = ast.parse(expression, mode="eval")
        return str(_safe_eval(tree))
    except Exception as exc:
        return f"Error: {exc}"


def build_agent(
    provider: ProviderNames = ProviderNames.ANTHROPIC,
    model: str | None = None,
    **llm_kwargs: Any,
):
    """Construct an agent that can call the calculator tool."""
    llm = create_llm(provider, model, **llm_kwargs)
    return create_agent(
        model=llm,
        tools=[calculator],
        system_prompt=(
            "You are a helpful assistant. Use the `calculator` tool for any "
            "arithmetic. Show the final answer concisely."
        ),
    )