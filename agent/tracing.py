"""One place to start Traccia tracing for both agents."""

import os
from pathlib import Path

import traccia
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
LOCAL_TRACE_FILE = ROOT / "traces.local.jsonl"

_started = False


def setup_tracing() -> bool:
    """Start Traccia. Returns True when traces go to the Traccia platform.

    With TRACCIA_API_KEY set, init() exports to TRACCIA_ENDPOINT and, because the
    openai-agents package is installed, registers its OpenAI Agents SDK trace
    processor, so every agent run, LLM call and tool call becomes a span.
    Without a key, spans go to a local JSONL file so the code still runs.

    auto_start_trace=False: each agent run gets its own trace instead of one
    "root" trace for the whole process.
    """
    global _started
    load_dotenv(ROOT / ".env")
    on_platform = bool(os.getenv("TRACCIA_API_KEY"))
    if _started:
        return on_platform
    if on_platform:
        traccia.init(auto_start_trace=False, service_name="agent-under-attack")
    else:
        traccia.init(
            auto_start_trace=False,
            service_name="agent-under-attack",
            use_otlp=False,
            enable_file_exporter=True,
            file_exporter_path=str(LOCAL_TRACE_FILE),
        )
    _started = True
    return on_platform


def current_trace_id() -> str | None:
    """Hex trace id of the span we are in, to find the run in the Traccia UI."""
    span = traccia.get_current_span()
    ctx = getattr(span, "context", None)
    trace_id = getattr(ctx, "trace_id", None)
    if not trace_id:
        return None
    return format(trace_id, "032x") if isinstance(trace_id, int) else str(trace_id)


def trace_link(trace_id: str | None) -> str | None:
    """Traccia's docs don't publish a trace URL format, so this is opt-in."""
    template = os.getenv("TRACCIA_TRACE_URL_TEMPLATE", "").strip()
    if not trace_id or not template:
        return None
    return template.format(trace_id=trace_id)


def flush() -> None:
    traccia.force_flush()
