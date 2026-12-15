from __future__ import annotations

import logging

from psycopg_pool import AsyncConnectionPool

from agent_server.config import settings

logger = logging.getLogger("agent.store")

_pool: AsyncConnectionPool | None = None
_saver = None
_store = None


async def _configure_conn(conn) -> None:
    await conn.execute(f'SET search_path TO "{settings.db_schema}", public')
    await conn.commit()


def get_pool() -> AsyncConnectionPool:
    if _pool is None:
        raise RuntimeError("agent DB pool 尚未初始化")
    return _pool


def get_saver():
    if _saver is None:
        raise RuntimeError("agent checkpointer 尚未初始化")
    return _saver


def get_store():
    if _store is None:
        raise RuntimeError("agent store 尚未初始化")
    return _store


async def init_pool_and_langgraph() -> None:
    """建立 psycopg 连接池并初始化 AsyncPostgresSaver / AsyncPostgresStore（setup 幂等）。"""
    global _pool, _saver, _store
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from langgraph.store.postgres.aio import AsyncPostgresStore

    if _pool is None:
        _pool = AsyncConnectionPool(
            conninfo=settings.psycopg_dsn,
            open=False,
            configure=_configure_conn,
            min_size=1,
            max_size=8,
            # 远程 PG 的空闲连接可能被网络/NAT 或服务端断开：
            # 取连接前探活，并定期回收空闲/老连接，避免拿到坏连接
            check=AsyncConnectionPool.check_connection,
            max_idle=180.0,
            max_lifetime=1800.0,
            timeout=10.0,
            reconnect_timeout=10.0,
            kwargs={"autocommit": True},
        )
        await _pool.open(wait=True)

    if _saver is None:
        _saver = AsyncPostgresSaver(_pool)
        await _saver.setup()

    if _store is None:
        _store = AsyncPostgresStore(_pool)
        await _store.setup()

    logger.info("agent checkpointer/store ready (schema=%s)", settings.db_schema)


async def close_pool() -> None:
    global _pool, _saver, _store
    if _pool is not None:
        await _pool.close()
    _pool = None
    _saver = None
    _store = None
