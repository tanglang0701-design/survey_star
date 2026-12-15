"""初始化 agent schema：建 schema + alembic 迁移 + langgraph checkpointer/store 表（幂等）。

用法：cd agent && uv run python scripts/init_db.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AGENT_DIR / "src"))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from agent_server.compat import ensure_windows_selector_loop  # noqa: E402
from agent_server.config import settings  # noqa: E402

ensure_windows_selector_loop()
from agent_server.db import dispose_engine  # noqa: E402
from agent_server.store import close_pool, init_pool_and_langgraph  # noqa: E402


async def create_schema() -> None:
    engine = create_async_engine(settings.database_url, poolclass=None)
    try:
        async with engine.begin() as conn:
            await conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{settings.db_schema}"'))
    finally:
        await engine.dispose()


def run_alembic() -> None:
    cfg = Config(str(AGENT_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(AGENT_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(cfg, "head")


async def setup_langgraph() -> None:
    await init_pool_and_langgraph()
    await close_pool()


async def show_tables() -> None:
    engine = create_async_engine(settings.database_url)
    try:
        async with engine.connect() as conn:
            rows = await conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = :s ORDER BY table_name"
                ),
                {"s": settings.db_schema},
            )
            names = [r[0] for r in rows]
        print(f"[{settings.db_schema}] tables ({len(names)}): {', '.join(names)}")
    finally:
        await engine.dispose()


def main() -> None:
    print(f"init_db: schema={settings.db_schema} db={settings.database_url.split('@')[-1]}")
    asyncio.run(create_schema())
    run_alembic()
    asyncio.run(setup_langgraph())
    asyncio.run(show_tables())
    asyncio.run(dispose_engine())
    print("init_db done")


if __name__ == "__main__":
    main()
