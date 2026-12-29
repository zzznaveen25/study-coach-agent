"""Structured logging with PII redaction and OpenTelemetry tracing."""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any

import structlog
from google.adk.plugins.base_plugin import BasePlugin
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

# Patterns for PII and secret redaction before emitting logs or trace spans
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_SECRET_RE = re.compile(r"\b(?:AIza[0-9A-Za-z_-]{20,}|ghp_[0-9A-Za-z]{20,}|sk-[0-9A-Za-z]{20,})\b")


def redact_pii(value: str) -> str:
    """Redacts emails, phone numbers, SSNs, and API tokens from text."""
    if not value:
        return value
    masked = _SECRET_RE.sub("[REDACTED_SECRET]", value)
    masked = _EMAIL_RE.sub("[REDACTED_EMAIL]", masked)
    masked = _SSN_RE.sub("[REDACTED_SSN]", masked)
    masked = _PHONE_RE.sub("[REDACTED_PHONE]", masked)
    return masked


def _redact_event_dict(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Structlog processor that recursively redacts PII from all log fields."""
    sanitized: dict[str, Any] = {}
    for key, val in event_dict.items():
        if isinstance(val, str):
            sanitized[key] = redact_pii(val)
        elif isinstance(val, dict):
            sanitized[key] = {
                k: redact_pii(v) if isinstance(v, str) else v for k, v in val.items()
            }
        else:
            sanitized[key] = val
    return sanitized


def configure_structured_logging() -> structlog.stdlib.BoundLogger:
    """Configures structlog with JSON output and PII redaction."""
    logging.basicConfig(format="%(message)s", level=logging.INFO)
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.stdlib.add_log_level,
            _redact_event_dict,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    return structlog.get_logger("study_coach.telemetry")


logger = configure_structured_logging()


def configure_telemetry(service_name: str | None = None) -> trace.Tracer:
    """Configures OpenTelemetry TracerProvider with OTLP (if set) or Console exporter."""
    resolved_name = service_name or os.getenv("OTEL_SERVICE_NAME", "study-coach-agent")
    provider = TracerProvider(resource=Resource.create({"service.name": resolved_name}))

    otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    if otlp_endpoint:
        exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
    else:
        exporter = ConsoleSpanExporter()

    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return trace.get_tracer(resolved_name)


class StudyCoachTelemetryPlugin(BasePlugin):
    """ADK plugin emitting OpenTelemetry spans and PII-redacted structured logs."""

    def __init__(self, tracer: trace.Tracer | None = None) -> None:
        super().__init__(name="study_coach_telemetry")
        self._tracer = tracer or trace.get_tracer("study-coach-agent")
        self._tool_starts: dict[str, float] = {}
        self.tool_call_count = 0
        self.tool_error_count = 0

    async def before_run_callback(self, *, invocation_context: Any) -> None:
        logger.info(
            "run_started",
            session_id=redact_pii(str(getattr(invocation_context, "session_id", "unknown"))),
        )

    async def after_run_callback(self, *, invocation_context: Any) -> None:
        logger.info(
            "run_finished",
            session_id=redact_pii(str(getattr(invocation_context, "session_id", "unknown"))),
            tool_calls=self.tool_call_count,
            tool_errors=self.tool_error_count,
        )

    async def before_tool_callback(
        self, *, tool: Any, tool_args: dict, tool_context: Any
    ) -> dict | None:
        self.tool_call_count += 1
        tool_name = getattr(tool, "name", str(tool))
        self._tool_starts[tool_name] = time.perf_counter()
        with self._tracer.start_as_current_span(f"tool.{tool_name}.start") as span:
            span.set_attribute("tool.name", tool_name)
            span.set_attribute("tool.args_keys", ",".join(sorted(tool_args.keys())))
        logger.info("tool_invoked", tool=tool_name, args_keys=sorted(tool_args.keys()))
        return None

    async def after_tool_callback(
        self, *, tool: Any, tool_args: dict, tool_context: Any, result: dict
    ) -> dict | None:
        tool_name = getattr(tool, "name", str(tool))
        start = self._tool_starts.pop(tool_name, None)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2) if start else 0.0
        status = result.get("status", "unknown") if isinstance(result, dict) else "unknown"
        if status == "error":
            self.tool_error_count += 1
        with self._tracer.start_as_current_span(f"tool.{tool_name}.end") as span:
            span.set_attribute("tool.name", tool_name)
            span.set_attribute("tool.status", status)
            span.set_attribute("tool.latency_ms", elapsed_ms)
        logger.info("tool_completed", tool=tool_name, status=status, latency_ms=elapsed_ms)
        return None

    async def on_tool_error_callback(
        self, *, tool: Any, tool_args: dict, tool_context: Any, error: Exception
    ) -> dict | None:
        self.tool_error_count += 1
        tool_name = getattr(tool, "name", str(tool))
        logger.error("tool_exception", tool=tool_name, error=redact_pii(repr(error)))
        return {
            "status": "error",
            "message": f"Tool '{tool_name}' encountered an unexpected error. Please try again.",
        }
