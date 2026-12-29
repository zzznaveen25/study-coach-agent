"""OpenTelemetry tracing and ADK telemetry plugin for observability."""

from __future__ import annotations

import logging
import os
import time
from typing import Any

from google.adk.plugins.base_plugin import BasePlugin
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

logger = logging.getLogger("study_coach.telemetry")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter('{"level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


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
    """ADK plugin that records spans, latency, and tool error counts."""

    def __init__(self, tracer: trace.Tracer | None = None) -> None:
        super().__init__(name="study_coach_telemetry")
        self._tracer = tracer or trace.get_tracer("study-coach-agent")
        self._tool_starts: dict[str, float] = {}
        self.tool_call_count = 0
        self.tool_error_count = 0

    async def before_run_callback(self, *, invocation_context: Any) -> None:
        logger.info("run_started session_id=%s", getattr(invocation_context, "session_id", "unknown"))

    async def after_run_callback(self, *, invocation_context: Any) -> None:
        logger.info(
            "run_finished session_id=%s tool_calls=%d tool_errors=%d",
            getattr(invocation_context, "session_id", "unknown"),
            self.tool_call_count,
            self.tool_error_count,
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
        logger.info("tool=%s status=%s latency_ms=%.2f", tool_name, status, elapsed_ms)
        return None

    async def on_tool_error_callback(
        self, *, tool: Any, tool_args: dict, tool_context: Any, error: Exception
    ) -> dict | None:
        self.tool_error_count += 1
        tool_name = getattr(tool, "name", str(tool))
        logger.error("tool=%s exception=%s", tool_name, repr(error))
        return {
            "status": "error",
            "message": f"Tool '{tool_name}' encountered an unexpected error. Please try again.",
        }
