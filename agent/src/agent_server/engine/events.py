from __future__ import annotations

import json
from typing import Any

TERMINAL_STATUSES = {"completed", "stopped", "failed", "cancelled", "expired"}


def encode_sse(seq: int, event_type: str, payload: dict[str, Any]) -> str:
    data = json.dumps(payload or {}, ensure_ascii=False, default=str)
    return f"id: {seq}\nevent: {event_type}\ndata: {data}\n\n"


def encode_ping() -> str:
    return ": ping\n\n"


def sse_headers() -> dict[str, str]:
    return {
        "Cache-Control": "no-cache, no-transform",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    }
