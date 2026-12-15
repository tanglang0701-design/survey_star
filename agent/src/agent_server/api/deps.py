from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_server import backend_client
from agent_server.backend_client import BackendError
from agent_server.db import session_scope
from agent_server.models import Thread


@dataclass
class AuthUser:
    id: int
    jwt: str
    username: str = ""
    nickname: str = ""


async def get_db():
    async with session_scope() as db:
        yield db


# 短期缓存 JWT 校验结果，避免每个请求都回调 backend /auth/me（单次 ~140ms）
_AUTH_CACHE_TTL_SECONDS = 60.0
_auth_cache: dict[str, tuple[AuthUser, float]] = {}


def _token_cache_key(jwt: str) -> str:
    return hashlib.sha256(jwt.encode("utf-8")).hexdigest()[:24]


async def get_current_user(request: Request) -> AuthUser:
    auth = request.headers.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="请先登录")
    jwt = auth[7:].strip()
    if not jwt:
        raise HTTPException(status_code=401, detail="请先登录")
    cache_key = _token_cache_key(jwt)
    now = time.monotonic()
    cached = _auth_cache.get(cache_key)
    if cached is not None and cached[1] > now:
        return cached[0]
    try:
        me = await backend_client.get_me(jwt)
    except BackendError as exc:
        if exc.status == 401:
            _auth_cache.pop(cache_key, None)
            raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
        raise HTTPException(status_code=502, detail=f"认证服务暂不可用：{exc.detail}")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"认证服务暂不可用：{exc}")
    try:
        user_id = int(me["id"])
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=502, detail="认证服务返回异常")
    user = AuthUser(
        id=user_id,
        jwt=jwt,
        username=str(me.get("username") or ""),
        nickname=str(me.get("nickname") or ""),
    )
    if len(_auth_cache) > 200:
        _auth_cache.clear()
    _auth_cache[cache_key] = (user, now + _AUTH_CACHE_TTL_SECONDS)
    return user


async def require_thread(db: AsyncSession, thread_id: uuid.UUID, user: AuthUser) -> Thread:
    thread = await db.get(Thread, thread_id)
    if thread is None or thread.user_id != user.id:
        raise HTTPException(status_code=404, detail="会话不存在")
    return thread


async def get_owned_thread(
    thread_id: uuid.UUID,
    user: AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Thread:
    return await require_thread(db, thread_id, user)
