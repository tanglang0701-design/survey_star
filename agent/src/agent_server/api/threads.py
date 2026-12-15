from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_server.api.deps import AuthUser, get_current_user, get_db, require_thread
from agent_server.models import Artifact, Interaction, Message, Run, Thread
from agent_server.store import get_saver
from agent_server.workspace import remove_thread_workspace

router = APIRouter(prefix="/threads", tags=["threads"])


class ThreadCreateIn(BaseModel):
    title: str | None = Field(default=None, max_length=50)


class ThreadPatchIn(BaseModel):
    title: str = Field(min_length=1, max_length=50)


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def thread_out(t: Thread) -> dict:
    return {
        "id": str(t.id),
        "title": t.title,
        "title_source": t.title_source,
        "created_at": _iso(t.created_at),
        "updated_at": _iso(t.updated_at),
    }


def run_out(r: Run) -> dict:
    return {
        "id": str(r.id),
        "status": r.status,
        "kind": r.kind,
        "message_id": str(r.assistant_message_id) if r.assistant_message_id else None,
        "last_seq": r.last_seq,
        "started_at": _iso(r.started_at),
    }


def artifact_out(a: Artifact) -> dict:
    return {
        "id": str(a.id),
        "survey_id": a.survey_id,
        "type": a.type,
        "title": a.title,
        "status": a.status,
        "slug": a.slug,
        "public_url": a.public_url,
        "question_count": a.question_count,
        "updated_at": _iso(a.updated_at),
    }


def interaction_out(i: Interaction) -> dict:
    return {
        "id": str(i.id),
        "kind": i.kind,
        "status": i.status,
        "source_agent": i.source_agent,
        "payload": i.payload,
        "response": i.response,
        "message_id": str(i.message_id) if i.message_id else None,
        "created_at": _iso(i.created_at),
    }


def message_out(m: Message) -> dict:
    return {
        "id": str(m.id),
        "role": m.role,
        "blocks": m.blocks or [],
        "status": m.status,
        "usage": m.usage,
        "error": m.error,
        "position": m.position,
        "created_at": _iso(m.created_at),
    }


@router.get("")
async def list_threads(
    limit: int = Query(30, ge=1, le=100),
    before_updated_at: str | None = None,
    user: AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Thread).where(Thread.user_id == user.id)
    if before_updated_at:
        try:
            cursor = datetime.fromisoformat(before_updated_at.replace("Z", "+00:00"))
            stmt = stmt.where(Thread.updated_at < cursor)
        except ValueError:
            raise HTTPException(status_code=400, detail="before_updated_at 格式错误")
    rows = list(
        await db.scalars(
            stmt.order_by(Thread.updated_at.desc(), Thread.id.desc()).limit(limit + 1)
        )
    )
    has_more = len(rows) > limit
    items = [thread_out(t) for t in rows[:limit]]
    return {"items": items, "has_more": has_more}


@router.post("")
async def create_thread(
    payload: ThreadCreateIn | None = None,
    user: AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    title = "新会话"
    title_source = "auto"
    if payload and payload.title and payload.title.strip():
        title = payload.title.strip()[:50]
        title_source = "manual"
    thread = Thread(id=uuid.uuid4(), user_id=user.id, title=title, title_source=title_source)
    db.add(thread)
    await db.commit()
    await db.refresh(thread)
    return thread_out(thread)


@router.get("/{thread_id}")
async def get_thread(
    thread_id: uuid.UUID,
    user: AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    thread = await require_thread(db, thread_id, user)
    active_run = await db.scalar(
        select(Run)
        .where(Run.thread_id == thread.id, Run.status.in_(("running", "waiting_input")))
        .order_by(Run.started_at.desc())
        .limit(1)
    )
    pending = await db.scalar(
        select(Interaction)
        .where(Interaction.thread_id == thread.id, Interaction.status == "pending")
        .order_by(Interaction.created_at.desc())
        .limit(1)
    )
    artifacts = list(
        await db.scalars(
            select(Artifact)
            .where(Artifact.thread_id == thread.id)
            .order_by(Artifact.updated_at.desc())
        )
    )
    return {
        "thread": thread_out(thread),
        "active_run": run_out(active_run) if active_run else None,
        "pending_interaction": interaction_out(pending) if pending else None,
        "artifacts": [artifact_out(a) for a in artifacts],
    }


@router.patch("/{thread_id}")
async def patch_thread(
    thread_id: uuid.UUID,
    payload: ThreadPatchIn,
    user: AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    thread = await require_thread(db, thread_id, user)
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="标题不能为空")
    thread.title = title[:50]
    thread.title_source = "manual"
    await db.commit()
    await db.refresh(thread)
    return thread_out(thread)


@router.delete("/{thread_id}")
async def delete_thread(
    thread_id: uuid.UUID,
    user: AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    thread = await require_thread(db, thread_id, user)
    await db.delete(thread)
    await db.commit()
    # 清理 checkpointer 数据与工作区目录
    try:
        saver = get_saver()
        await saver.adelete_thread(str(thread_id))
    except Exception:  # noqa: BLE001
        pass
    remove_thread_workspace(user.id, thread_id)
    return {"ok": True}


@router.get("/{thread_id}/messages")
async def list_messages(
    thread_id: uuid.UUID,
    limit: int = Query(30, ge=1, le=100),
    before_position: int | None = None,
    user: AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    thread = await require_thread(db, thread_id, user)
    stmt = select(Message).where(
        Message.thread_id == thread.id, Message.status != "superseded"
    )
    if before_position is not None:
        stmt = stmt.where(Message.position < before_position)
    rows = list(
        await db.scalars(stmt.order_by(Message.position.desc()).limit(limit + 1))
    )
    has_more = len(rows) > limit
    rows = rows[:limit]
    rows.reverse()
    return {"items": [message_out(m) for m in rows], "has_more": has_more}


@router.get("/{thread_id}/artifacts")
async def list_artifacts(
    thread_id: uuid.UUID,
    user: AuthUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    thread = await require_thread(db, thread_id, user)
    rows = list(
        await db.scalars(
            select(Artifact)
            .where(Artifact.thread_id == thread.id)
            .order_by(Artifact.updated_at.desc())
        )
    )
    return {"items": [artifact_out(a) for a in rows]}
