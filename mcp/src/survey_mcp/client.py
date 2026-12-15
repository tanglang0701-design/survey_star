from typing import Any

import httpx
from mcp.server.fastmcp import Context

from survey_mcp.auth import ToolError, resolve_authorization
from survey_mcp.config import LOG, SURVEY_API_BASE

DEFAULT_TIMEOUT = 20.0
EXPORT_TIMEOUT = 30.0


def _detail_text(payload: Any) -> str:
    if isinstance(payload, dict):
        detail = payload.get("detail", payload)
    else:
        detail = payload
    if isinstance(detail, list):
        parts = []
        for item in detail:
            if isinstance(item, dict):
                parts.append(str(item.get("msg", item)))
            else:
                parts.append(str(item))
        return "；".join(parts)
    return str(detail)


async def api_request(
    ctx: Context,
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json: dict[str, Any] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    raw: bool = False,
) -> Any:
    headers = {"Authorization": resolve_authorization(ctx)}
    url = f"{SURVEY_API_BASE}{path}"
    try:
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            response = await client.request(
                method,
                url,
                params=params,
                json=json,
                headers=headers,
            )
    except httpx.TimeoutException:
        raise ToolError("请求 surveyStar 后端超时，请稍后重试")
    except httpx.HTTPError:
        raise ToolError("无法连接 surveyStar 后端，请确认后端服务已启动且 SURVEY_API_BASE 配置正确")

    if response.status_code >= 400:
        try:
            payload = response.json()
        except ValueError:
            payload = response.text
        message = _detail_text(payload)
        status = response.status_code
        LOG.info("backend %s %s -> %s", method, path, status)
        if status == 401:
            raise ToolError("Token 无效或已过期，请到 surveyStar 个人中心 → API Token 重新生成或更换")
        if status == 403:
            raise ToolError("无权访问该资源或账号已停用")
        if status == 404:
            raise ToolError(message if message and message != "Not Found" else "内容不存在或不属于当前用户")
        if status == 400:
            raise ToolError(message or "请求参数有误")
        if status == 409:
            raise ToolError(message or "操作冲突，请稍后重试")
        if status == 422:
            raise ToolError(f"参数校验失败：{message}")
        if status == 429:
            raise ToolError("请求过于频繁，请稍后再试")
        if status >= 500:
            raise ToolError("平台暂时不可用，请稍后重试")
        raise ToolError(message or f"平台返回错误（{status}）")

    if raw:
        return response.content
    if response.status_code == 204 or not response.content:
        return None
    return response.json()
