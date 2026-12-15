import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_jwt_user, hash_api_token
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import ApiToken, User
from app.schemas import LoginIn, PasswordIn, RegisterIn, TokenCreateIn
from app.services.points import ensure_account

router = APIRouter(prefix="/auth", tags=["auth"])

USERNAME_RE = re.compile(r"^[A-Za-z0-9_一-龥]{3,30}$")


def user_out(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "nickname": user.nickname or user.username,
        "status": user.status,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def _auth_response(user: User) -> dict:
    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": user_out(user),
    }


@router.post("/register")
async def register(payload: RegisterIn, db: AsyncSession = Depends(get_db)):
    username = payload.username.strip()
    if not USERNAME_RE.match(username):
        raise HTTPException(status_code=400, detail="用户名需为 3–30 位字母、数字、下划线或中文")
    if len(payload.password) < 6 or len(payload.password) > 64:
        raise HTTPException(status_code=400, detail="密码长度需为 6–64 位")
    exists_user = await db.scalar(select(User).where(User.username == username))
    if exists_user:
        raise HTTPException(status_code=400, detail="用户名已被注册")
    nickname = (payload.nickname or "").strip() or username
    if len(nickname) > 50:
        raise HTTPException(status_code=400, detail="昵称不能超过 50 个字符")
    user = User(
        username=username,
        password_hash=hash_password(payload.password),
        nickname=nickname,
        status="active",
    )
    db.add(user)
    await db.flush()
    await ensure_account(db, user.id)
    await db.commit()
    await db.refresh(user)
    return _auth_response(user)


@router.post("/login")
async def login(payload: LoginIn, db: AsyncSession = Depends(get_db)):
    username = payload.username.strip()
    user = await db.scalar(select(User).where(User.username == username))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="账号已被禁用")
    return _auth_response(user)


@router.get("/me")
async def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.put("/password")
async def change_password(
    payload: PasswordIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(payload.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="原密码不正确")
    if len(payload.new_password) < 6 or len(payload.new_password) > 64:
        raise HTTPException(status_code=400, detail="新密码长度需为 6–64 位")
    if payload.old_password == payload.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与原密码相同")
    user.password_hash = hash_password(payload.new_password)
    user.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return {"ok": True}


def _token_out(t: ApiToken, now: datetime) -> dict:
    return {
        "id": t.id,
        "name": t.name,
        "token_prefix": t.token_prefix,
        "expires_at": t.expires_at.isoformat() if t.expires_at else None,
        "last_used_at": t.last_used_at.isoformat() if t.last_used_at else None,
        "revoked_at": t.revoked_at.isoformat() if t.revoked_at else None,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "is_active": t.revoked_at is None and t.expires_at is not None and t.expires_at > now,
    }


@router.get("/tokens")
async def list_tokens(
    user: User = Depends(get_jwt_user),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    rows = await db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == user.id)
        .order_by(ApiToken.created_at.desc(), ApiToken.id.desc())
    )
    return {"items": [_token_out(t, now) for t in rows]}


@router.post("/tokens")
async def create_token(
    payload: TokenCreateIn,
    user: User = Depends(get_jwt_user),
    db: AsyncSession = Depends(get_db),
):
    name = (payload.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Token 名称不能为空")
    if len(name) > 64:
        raise HTTPException(status_code=400, detail="Token 名称不能超过 64 个字符")
    days = payload.expires_in_days if payload.expires_in_days is not None else 90
    if isinstance(days, bool) or not isinstance(days, int) or days < 1 or days > 365:
        raise HTTPException(status_code=400, detail="有效期需为 1–365 天")

    now = datetime.now(timezone.utc)
    active_count = int(
        await db.scalar(
            select(func.count())
            .select_from(ApiToken)
            .where(
                ApiToken.user_id == user.id,
                ApiToken.revoked_at.is_(None),
                ApiToken.expires_at > now,
            )
        )
        or 0
    )
    if active_count >= 10:
        raise HTTPException(status_code=409, detail="最多保留 10 个有效 Token，请先吊销不用的 Token")

    raw = "svt_" + secrets.token_urlsafe(32)
    token = ApiToken(
        user_id=user.id,
        name=name,
        token_hash=hash_api_token(raw),
        token_prefix=raw[:10],
        expires_at=now + timedelta(days=days),
    )
    db.add(token)
    await db.commit()
    await db.refresh(token)
    return {
        "id": token.id,
        "name": token.name,
        "token": raw,
        "token_prefix": token.token_prefix,
        "expires_at": token.expires_at.isoformat(),
        "created_at": token.created_at.isoformat() if token.created_at else None,
    }


@router.delete("/tokens/{token_id}")
async def revoke_token(
    token_id: int,
    user: User = Depends(get_jwt_user),
    db: AsyncSession = Depends(get_db),
):
    token = await db.get(ApiToken, token_id)
    if token is None or token.user_id != user.id:
        raise HTTPException(status_code=404, detail="Token 不存在")
    if token.revoked_at is None:
        token.revoked_at = datetime.now(timezone.utc)
        await db.commit()
    return {"ok": True}
