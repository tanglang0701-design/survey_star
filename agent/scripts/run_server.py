"""启动 agent 服务（Windows 下使用 SelectorEventLoop 以兼容 psycopg 异步）。

用法：cd agent && uv run python scripts/run_server.py
"""
from __future__ import annotations

import asyncio
import selectors
import sys
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AGENT_DIR / "src"))

from agent_server.config import settings  # noqa: E402

import uvicorn  # noqa: E402


def main() -> None:
    config = uvicorn.Config(
        "agent_server.main:app",
        host=settings.app_host,
        port=settings.app_port,
        workers=1,
        loop="asyncio",
        log_level="info",
    )
    server = uvicorn.Server(config)
    if sys.platform == "win32":
        loop = asyncio.SelectorEventLoop(selectors.SelectSelector())
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(server.serve())
        finally:
            try:
                loop.close()
            except Exception:  # noqa: BLE001
                pass
    else:
        asyncio.run(server.serve())


if __name__ == "__main__":
    main()
