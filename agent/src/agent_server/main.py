from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from agent_server import __version__, backend_client
from agent_server.api import chat, health, memory, threads
from agent_server.config import settings
from agent_server.db import dispose_engine
from agent_server.engine.runner import cleanup_stale_waiting, recover_stale_runs, run_manager
from agent_server.rag import embeddings, qdrant_store
from agent_server.store import close_pool, init_pool_and_langgraph

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("agent.main")


async def _cleanup_loop() -> None:
    while True:
        await asyncio.sleep(3600)
        try:
            n = await cleanup_stale_waiting()
            if n:
                logger.info("cleanup stale waiting interactions: %s", n)
        except Exception as exc:  # noqa: BLE001
            logger.warning("cleanup stale waiting failed: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pool_and_langgraph()
    try:
        await recover_stale_runs()
        await cleanup_stale_waiting()
    except Exception as exc:  # noqa: BLE001
        logger.warning("startup recovery failed: %s", exc)
    cleanup_task = asyncio.create_task(_cleanup_loop())
    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except (asyncio.CancelledError, Exception):
            pass
        await run_manager.shutdown()
        await backend_client.close_client()
        await embeddings.close_clients()
        await qdrant_store.close_qdrant()
        await close_pool()
        await dispose_engine()


app = FastAPI(title="surveyStar Agent", version=__version__, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/agent-api"
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(threads.router, prefix=API_PREFIX)
app.include_router(memory.router, prefix=API_PREFIX)
# chat 路由较多且路径与 threads 共享前缀，放在最后
app.include_router(chat.router, prefix=API_PREFIX)


def _error_response(status: int, code: str, detail: str, extra: dict | None = None) -> JSONResponse:
    body = {"code": code, "detail": detail}
    if extra:
        body.update(extra)
    return JSONResponse(status_code=status, content=body)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request, exc: HTTPException):
    code_map = {400: "invalid_request", 401: "auth_failed", 402: "insufficient_points", 404: "not_found", 409: "conflict", 429: "rate_limited"}
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return _error_response(exc.status_code, code_map.get(exc.status_code, "error"), detail)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request, exc: Exception):
    logger.exception("unhandled error: %s", exc)
    return _error_response(500, "internal_error", "服务内部错误，请稍后重试")
