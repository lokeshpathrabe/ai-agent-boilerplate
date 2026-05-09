"""Phoenix / OpenTelemetry tracing setup for the FastAPI backend."""

from __future__ import annotations

import logging
import os
from threading import Lock
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from fastapi import FastAPI

logger = logging.getLogger(__name__)

_PROVIDER_LOCK = Lock()
_tracer_provider = None


def _is_truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def setup_tracing(app: FastAPI) -> None:
    """Configure Phoenix tracing and instrument the FastAPI app + LangChain.

    Idempotent: safe to call once at startup. Controlled via env:
      - PHOENIX_TRACING_ENABLED  (default: true)
      - PHOENIX_COLLECTOR_ENDPOINT (default: http://localhost:6006)
      - PHOENIX_PROJECT_NAME (default: language-agent)
    """
    global _tracer_provider

    if not _is_truthy(os.getenv("PHOENIX_TRACING_ENABLED", "true")):
        logger.info("Phoenix tracing disabled via PHOENIX_TRACING_ENABLED")
        return

    with _PROVIDER_LOCK:
        if _tracer_provider is not None:
            return

        from openinference.instrumentation.langchain import LangChainInstrumentor
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from phoenix.otel import register

        endpoint = os.getenv("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006")
        project_name = os.getenv("PHOENIX_PROJECT_NAME", "language-agent")

        try:
            _tracer_provider = register(
                project_name=project_name,
                endpoint=f"{endpoint.rstrip('/')}/v1/traces",
                set_global_tracer_provider=False
            )
            # _tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        except Exception:
            logger.exception(
                "Failed to register Phoenix tracer (endpoint=%s); tracing disabled",
                endpoint,
            )
            return

        LangChainInstrumentor().instrument(tracer_provider=_tracer_provider)
        FastAPIInstrumentor.instrument_app(app, tracer_provider=_tracer_provider)

        logger.info(
            "Phoenix tracing enabled (project=%s, endpoint=%s)",
            project_name,
            endpoint,
        )


def get_tracer(name: str = "language-agent"):
    """Return an OpenTelemetry tracer for manual span creation."""
    from opentelemetry import trace

    return trace.get_tracer(name)
