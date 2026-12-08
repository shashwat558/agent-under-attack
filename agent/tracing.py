import os
from pathlib import Path

import traccia
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
LOCAL_TRACE_FILE = ROOT / "traces.local.jsonl"

_started = False


def setup_tracing() -> bool:
    global _started
    load_dotenv(ROOT / ".env")
    load_dotenv(ROOT / ".env.local")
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
    span = traccia.get_current_span()
    ctx = getattr(span, "context", None)
    trace_id = getattr(ctx, "trace_id", None)
    if not trace_id:
        return None
    return format(trace_id, "032x") if isinstance(trace_id, int) else str(trace_id)


def trace_link(trace_id: str | None) -> str | None:
    template = os.getenv("TRACCIA_TRACE_URL_TEMPLATE", "").strip()
    if not trace_id or not template:
        return None
    return template.format(trace_id=trace_id)


def flush() -> None:
    traccia.force_flush()
