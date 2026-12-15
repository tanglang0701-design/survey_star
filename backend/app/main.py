import json
import logging
import os
import re
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import ai_points, auth, help, public, report, stats, surveys
from app.core.config import settings

logger = logging.getLogger("surveystar.audit")

app = FastAPI(title="surveyStar API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.middleware("http")
async def api_token_audit_middleware(request: Request, call_next):
    response = await call_next(request)
    if (
        request.method in ("POST", "PUT", "DELETE", "PATCH")
        and getattr(request.state, "auth_method", None) == "token"
    ):
        m = re.search(r"/surveys/(\d+)", request.url.path)
        logger.info(
            "api_token_audit %s",
            json.dumps(
                {
                    "user_id": getattr(request.state, "user_id", None),
                    "token_id": getattr(request.state, "token_id", None),
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "survey_id": int(m.group(1)) if m else None,
                },
                ensure_ascii=False,
            ),
        )
    return response


API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(surveys.router, prefix=API_PREFIX)
app.include_router(public.router, prefix=API_PREFIX)
# report 路由需在 stats 之前注册，避免 /responses/raw 被 /responses/{response_id:int} 抢先匹配
app.include_router(report.router, prefix=API_PREFIX)
app.include_router(stats.router, prefix=API_PREFIX)
app.include_router(ai_points.router, prefix=API_PREFIX)
app.include_router(help.router, prefix=API_PREFIX)


@app.get(f"{API_PREFIX}/health")
async def health():
    return {"status": "ok", "name": "surveyStar"}


AGENT_API_BASE = os.getenv("AGENT_API_BASE", "http://127.0.0.1:8300").rstrip("/")

_agent_client: httpx.AsyncClient | None = None


def _get_agent_client() -> httpx.AsyncClient:
    global _agent_client
    if _agent_client is None:
        _agent_client = httpx.AsyncClient(
            trust_env=False,
            timeout=httpx.Timeout(None, connect=5.0),
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
        )
    return _agent_client


@app.api_route(
    "/agent-api/{full_path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    include_in_schema=False,
)
async def proxy_agent_api(full_path: str, request: Request):
    """把 /agent-api/* 反向代理到 agent 服务（:8300），支持 SSE 流式透传。"""
    url = f"{AGENT_API_BASE}/agent-api/{full_path}"
    if request.url.query:
        url += "?" + request.url.query
    headers: dict[str, str] = {}
    for name in ("authorization", "content-type", "accept", "last-event-id", "cache-control"):
        value = request.headers.get(name)
        if value:
            headers[name] = value
    body = None
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        body = await request.body()
    client = _get_agent_client()
    try:
        upstream_req = client.build_request(request.method, url, headers=headers, content=body)
        upstream = await client.send(upstream_req, stream=True)
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=502,
            content={"code": "agent_unavailable", "detail": f"AI 助手服务不可用：{exc}"},
        )
    resp_headers: dict[str, str] = {}
    for name in ("content-type", "cache-control", "x-accel-buffering", "content-disposition"):
        value = upstream.headers.get(name)
        if value:
            resp_headers[name] = value

    async def body_iter():
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await upstream.aclose()

    return StreamingResponse(
        body_iter(),
        status_code=upstream.status_code,
        headers=resp_headers,
    )


# 生产模式下若存在前端构建产物，则直接由后端托管 SPA
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
