from fastapi import FastAPI, HTTPException
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from src.agent.graph import build_agent
from src.agent.llm.base_provider import ProviderNames
from src.agent.llm import init, AnthropicProvider
from src.app.tracing import get_tracer, setup_tracing
from src.app.logging_config import setup_logging
import logging

setup_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Language Agent Backend",
    description="Backend API for Language Agent System",
    version="0.1.0",
)

setup_tracing(app)
_tracer = get_tracer("language-agent.app")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="User message to send to the model")
    system: str | None = Field(default=None, description="Optional system prompt")
    model: str = Field(default=next(iter(AnthropicProvider.supported_models)), description="Override the default model")
    provider: ProviderNames = Field(default=ProviderNames.ANTHROPIC, description="Override the default provider (e.g. 'anthropic')")


class ChatResponse(BaseModel):
    reply: str
    model: str
    provider: str


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "language-agent-backend"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Send a message to the Anthropic model and return its reply."""
    logger.info("starting chat request processing")
    with _tracer.start_as_current_span("chat") as span:
        span.set_attribute("openinference.span.kind", "CHAIN")
        span.set_attribute("input.value", request.message)
        span.set_attribute("llm.model_name", request.model)
        span.set_attribute("llm.provider", request.provider.value)

        try:
            llm = init(provider_name=request.provider, model=request.model)
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        messages = []
        if request.system:
            messages.append(SystemMessage(content=request.system))
        messages.append(HumanMessage(content=request.message))

        result = await llm.ainvoke(messages)
        reply = result.content if isinstance(result.content, str) else str(result.content)

        span.set_attribute("output.value", reply)
        return ChatResponse(
            reply=reply,
            model=getattr(llm, "model", request.model or ""),
            provider=ProviderNames.ANTHROPIC.value,
        )
    
@app.post("/agent", response_model=ChatResponse)
async def agent(request: ChatRequest) -> ChatResponse:
    """Send a message to the LangChain agent and return its reply."""
    with _tracer.start_as_current_span("agent") as span:
        span.set_attribute("openinference.span.kind", "CHAIN")
        span.set_attribute("input.value", request.message)
        span.set_attribute("llm.model_name", request.model)
        span.set_attribute("llm.provider", request.provider.value)

        try:
            _agent = build_agent(provider=request.provider, model=request.model)
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        result = await _agent.ainvoke({"messages": [{"role": "user", "content": request.message}]})
        reply = result["messages"][-1].content

        span.set_attribute("output.value", reply)
        return ChatResponse(
            reply=reply,
            model=getattr(_agent, "model", request.model or ""),
            provider=request.provider.value,
        )