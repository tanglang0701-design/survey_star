import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import ApiToken, Survey, User

bearer_scheme = HTTPBearer(auto_error=False)


def hash_api_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass
class AuthContext:
    user: User
    method: str  # "jwt" | "token"
    token_id: int | None = None
    token_prefix: str | None = None


async def get_auth_context(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> AuthContext:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="请先登录")
    raw = credentials.credentials

    if raw.startswith("svt_"):
        now = datetime.now(timezone.utc)
        token_row = await db.scalar(
            select(ApiToken).where(ApiToken.token_hash == hash_api_token(raw))
        )
        if (
            token_row is None
            or token_row.revoked_at is not None
            or token_row.expires_at <= now
        ):
            raise HTTPException(status_code=401, detail="认证失败或凭证已过期")
        user = await db.get(User, token_row.user_id)
        if user is None or user.status != "active":
            raise HTTPException(status_code=401, detail="认证失败或凭证已过期")
        # 最近使用时间按 60 秒节流更新，避免每个请求都写库
        if token_row.last_used_at is None or token_row.last_used_at <= now - timedelta(seconds=60):
            await db.execute(
                update(ApiToken).where(ApiToken.id == token_row.id).values(last_used_at=now)
            )
            await db.commit()
        ctx = AuthContext(
            user=user,
            method="token",
            token_id=token_row.id,
            token_prefix=token_row.token_prefix,
        )
    else:
        user_id = decode_access_token(raw)
        if user_id is None:
            raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
        user = await db.get(User, user_id)
        if user is None or user.status != "active":
            raise HTTPException(status_code=401, detail="账号不存在或已被禁用")
        ctx = AuthContext(user=user, method="jwt")

    request.state.auth_method = ctx.method
    request.state.token_id = ctx.token_id
    request.state.user_id = ctx.user.id
    return ctx


async def get_current_user(context: AuthContext = Depends(get_auth_context)) -> User:
    return context.user


async def get_jwt_user(context: AuthContext = Depends(get_auth_context)) -> User:
    """仅允许 JWT 登录凭证访问（用于 Token 管理等敏感接口，禁止 API Token 自举）。"""
    if context.method != "jwt":
        raise HTTPException(status_code=403, detail="API Token 不能管理 Token，请使用账号登录凭证")
    return context.user


async def get_owned_survey(
    survey_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Survey:
    survey = await db.get(Survey, survey_id)
    if survey is None or survey.deleted_at is not None:
        raise HTTPException(status_code=404, detail="问卷不存在")
    if survey.user_id != user.id:
        raise HTTPException(status_code=403, detail="无权访问该问卷")
    return survey
