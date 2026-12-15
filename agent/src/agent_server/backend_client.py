from __future__ import annotations

import logging
from typing import Any

import httpx

from agent_server.config import settings

logger = logging.getLogger("agent.backend")

_client: httpx.AsyncClient | None = None


class BackendError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        # trust_env=False：避免本机系统代理拦截 localhost 请求
        _client = httpx.AsyncClient(
            base_url=settings.backend_api_base,
            trust_env=False,
            timeout=httpx.Timeout(30.0, connect=5.0),
        )
    return _client


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def _auth_headers(jwt: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {jwt}"}


async def _json_or_detail(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except Exception:
        return {"detail": resp.text[:500]}


async def get_me(jwt: str) -> dict:
    resp = await get_client().get("/api/v1/auth/me", headers=_auth_headers(jwt))
    if resp.status_code == 401:
        raise BackendError(401, "登录已过期，请重新登录")
    if resp.status_code >= 400:
        raise BackendError(resp.status_code, str((await _json_or_detail(resp)).get("detail", "认证失败")))
    return resp.json()


async def get_account(jwt: str) -> dict:
    resp = await get_client().get("/api/v1/ai-points/account", headers=_auth_headers(jwt))
    if resp.status_code >= 400:
        data = await _json_or_detail(resp)
        raise BackendError(resp.status_code, str(data.get("detail", "获取点数失败")))
    return resp.json()


async def consume_points(
    jwt: str, amount: int, remark: str, ref_type: str | None = None, ref_id: str | None = None
) -> tuple[int, dict]:
    """返回 (status_code, body)。402 表示余额不足；其他 4xx/5xx 由调用方处理。"""
    body: dict[str, Any] = {"amount": amount, "remark": remark[:255]}
    if ref_type:
        body["ref_type"] = ref_type[:50]
    if ref_id:
        body["ref_id"] = ref_id[:64]
    resp = await get_client().post(
        "/api/v1/ai-points/consume", headers=_auth_headers(jwt), json=body
    )
    data = await _json_or_detail(resp)
    return resp.status_code, data if isinstance(data, dict) else {"detail": str(data)}


async def get_survey(jwt: str, survey_id: int) -> dict | None:
    """读取问卷详情（供审批卡片展示标题/状态等）。失败返回 None。"""
    try:
        resp = await get_client().get(
            f"/api/v1/surveys/{int(survey_id)}", headers=_auth_headers(jwt)
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict):
                return data
    except Exception as exc:  # noqa: BLE001
        logger.warning("backend get_survey failed survey_id=%s err=%s", survey_id, exc)
    return None
