from __future__ import annotations

import asyncio
import sys


def ensure_windows_selector_loop() -> None:
    """psycopg 异步连接在 Windows 上不支持 ProactorEventLoop，需要切换到 SelectorEventLoop。"""
    if sys.platform == "win32":
        try:
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
