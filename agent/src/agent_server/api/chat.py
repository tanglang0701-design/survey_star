from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from agent_server import backend_client
from agent_server.api.deps import AuthUser, get_current_user, require_thread
from agent_server.backend_client import BackendError
from agent_server.config import settings
from agent_server.db import session_scope
from agent_server.engine.events import sse_headers
from agent_server.engine.runner import run_manager
from agent_server.models import Interaction, Message, Run, Thread
from agent_server.store import get_saver

logger = logging.getLogger("agent.api.chat")

router = APIRouter(prefix="/threads", tags=["agent-chat"])


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    client_msg_id: str | None = Field(default=None, max_length=64)


class ResumeIn(BaseModel):
    interaction_id: uuid.UUID
    action: str = Field(min_length=1, max_length=16)
    answers: dict | None = None
    text: str | None = Field(default=None, max_length=4000)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _sse(gen) -> StreamingResponse:
    return StreamingResponse(
        gen, media_type="text/event-stream; charset=utf-8", headers=sse_headers()
    )


def _make_title(text: str) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) > 30:
        return cleaned[:30] + "…"
    return cleaned or "新会话"


def _user_text_from_blocks(blocks: list | None) -> str:
    parts = [str(b.get("text") or "") for b in (blocks or []) if isinstance(b, dict) and b.get("type") == "text"]
    return "\n".join(p for p in parts if p).strip()


async def _ensure_balance(jwt: str) -> int:
    try:
        acc = await backend_client.get_account(jwt)
    except BackendError as exc:
        if exc.status == 401:
            raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
        raise HTTPException(status_code=502, detail=f"计费服务暂不可用：{exc.detail}")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"计费服务暂不可用：{exc}")
    balance = int(acc.get("balance") or 0)
    if balance < settings.points_min_per_run:
        raise HTTPException(status_code=402, detail="AI 点数不足")
    return balance


async def _latest_checkpoint_id(thread_id: uuid.UUID) -> str | None:
    try:
        state = await get_saver().aget_tuple({"configurable": {"thread_id": str(thread_id)}})
        if state is None:
            return None
        cfg = getattr(state, "config", None) or {}
        if isinstance(cfg, dict):
            cpid = (cfg.get("configurable") or {}).get("checkpoint_id")
            if cpid:
                return str(cpid)
        cp = getattr(state, "checkpoint", None)
        if isinstance(cp, dict) and cp.get("id"):
            return str(cp["id"])
    except Exception as exc:  # noqa: BLE001
        logger.debug("get latest checkpoint id failed: %s", exc)
    return None


async def _ensure_no_active_run(db: AsyncSession, thread_id: uuid.UUID) -> None:
    active = await db.scalar(
        select(Run.id)
        .where(Run.thread_id == thread_id, Run.status.in_(("running", "waiting_input")))
        .limit(1)
    )
    if active is not None:
        raise HTTPException(status_code=409, detail="当前会话正在生成中，请稍候")


async def _check_user_limits(db: AsyncSession, user: AuthUser) -> None:
    if not run_manager.check_rate_limit(user.id):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
    count = int(
        await db.scalar(
            select(func.count())
            .select_from(Run)
            .where(Run.user_id == user.id, Run.status.in_(("running", "waiting_input")))
        )
        or 0
    )
    if count >= settings.rate_limit_concurrent_runs_per_user:
        raise HTTPException(status_code=429, detail="同时进行的任务过多，请稍后再试")


@router.post("/{thread_id}/chat")
async def chat(
    thread_id: uuid.UUID,
    payload: ChatIn,
    user: AuthUser = Depends(get_current_user),
):
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="消息不能为空")

    # 注意：SSE 接口不能用 Depends(get_db)，否则数据库连接会被长连接一直占用；
    # 这里用短生命周期 session_scope，事务结束后立即归还连接再开始流式响应。
    async with session_scope() as db:
        thread = await db.scalar(
            select(Thread)
            .where(Thread.id == thread_id, Thread.user_id == user.id)
            .with_for_update()
        )
        if thread is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        await _ensure_no_active_run(db, thread_id)
        await _check_user_limits(db, user)
        await _ensure_balance(user.jwt)

        max_pos = int(
            await db.scalar(
                select(func.max(Message.position)).where(
                    Message.thread_id == thread_id, Message.status != "superseded"
                )
            )
            or 0
        )
        user_pos = max_pos + 1
        assistant_pos = max_pos + 2
        base_checkpoint_id = await _latest_checkpoint_id(thread_id)

        title_event: str | None = None
        if thread.title_source == "auto" and (thread.title in ("新会话", "") or max_pos == 0):
            new_title = _make_title(message)
            if new_title != thread.title:
                thread.title = new_title
                title_event = new_title

        user_message_id = uuid.uuid4()
        assistant_message_id = uuid.uuid4()
        run_id = uuid.uuid4()
        now = _utcnow()

        user_msg = Message(
            id=user_message_id,
            thread_id=thread_id,
            user_id=user.id,
            role="user",
            blocks=[{"type": "text", "text": message}],
            status="done",
            position=user_pos,
        )
        run = Run(
            id=run_id,
            thread_id=thread_id,
            user_id=user.id,
            kind="chat",
            status="running",
            user_message_id=user_message_id,
            assistant_message_id=assistant_message_id,
            base_checkpoint_id=base_checkpoint_id,
            last_seq=0,
            usage={},
        )
        assistant_msg = Message(
            id=assistant_message_id,
            thread_id=thread_id,
            user_id=user.id,
            run_id=run_id,
            role="assistant",
            blocks=[],
            status="streaming",
            position=assistant_pos,
        )
        thread.updated_at = now
        try:
            db.add(run)
            await db.flush()
            db.add_all([user_msg, assistant_msg])
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(status_code=409, detail="当前会话正在生成中，请稍候")
        thread_title = thread.title

    handle = run_manager.create_handle(
        str(run_id), str(thread_id), user.id, user.jwt, thread_title, last_seq=0
    )
    handle.task = run_manager.spawn(
        run_manager.execute_run(
            handle,
            mode="chat",
            assistant_message_id=assistant_message_id,
            user_message_id=user_message_id,
            user_text=message,
            title_event=title_event,
        )
    )
    return _sse(run_manager.sse_stream(str(run_id), 0))


def _build_resume(inter: Interaction, payload: ResumeIn) -> tuple[str, dict, dict]:
    action = payload.action
    if inter.kind == "approval":
        if action == "approve":
            return "approved", {"approved": True}, {"approved": True}
        if action == "reject":
            return "rejected", {"approved": False}, {"approved": False}
        raise HTTPException(status_code=400, detail="审批交互仅支持 approve / reject")
    if inter.kind == "ask_user":
        if action == "submit":
            raw = payload.answers
            if raw is not None and not isinstance(raw, dict):
                raise HTTPException(status_code=400, detail="answers 必须是对象")
            clean: dict[str, dict] = {}
            for k, v in (raw or {}).items():
                if not isinstance(k, str) or not isinstance(v, dict):
                    continue
                sel = v.get("selected") or []
                if not isinstance(sel, list):
                    sel = [sel] if sel else []
                sel = [str(x) for x in sel if x is not None][:10]
                other = str(v.get("other") or "")[:500]
                clean[k[:32]] = {"selected": sel, "other": other}
            resp = {"mode": "form", "answers": clean}
            return "submitted", resp, resp
        if action == "skip":
            resp = {"mode": "skip"}
            return "skipped", resp, resp
        if action == "text":
            text = (payload.text or "").strip()
            if not text:
                raise HTTPException(status_code=400, detail="回复内容不能为空")
            resp = {"mode": "text", "text": text[:4000]}
            return "text", resp, resp
        raise HTTPException(status_code=400, detail="补充信息交互仅支持 submit / skip / text")
    raise HTTPException(status_code=400, detail="未知的交互类型")


@router.post("/{thread_id}/resume")
async def resume(
    thread_id: uuid.UUID,
    payload: ResumeIn,
    user: AuthUser = Depends(get_current_user),
):
    async with session_scope() as db:
        thread = await require_thread(db, thread_id, user)
        inter = await db.get(Interaction, payload.interaction_id)
        if inter is None or inter.thread_id != thread_id:
            raise HTTPException(status_code=404, detail="交互不存在")
        if inter.status != "pending":
            raise HTTPException(status_code=409, detail="该交互已处理")
        run = await db.get(Run, inter.run_id)
        if run is None or run.status != "waiting_input":
            raise HTTPException(status_code=409, detail="当前会话不在等待交互状态")

        status, response, resume_value = _build_resume(inter, payload)
        await _ensure_balance(user.jwt)

        now = _utcnow()
        res = await db.execute(
            update(Interaction)
            .where(Interaction.id == inter.id, Interaction.status == "pending")
            .values(status=status, response=response, resolved_at=now)
        )
        if res.rowcount == 0:
            await db.rollback()
            raise HTTPException(status_code=409, detail="该交互已处理")

        assistant_msg = (
            await db.get(Message, run.assistant_message_id) if run.assistant_message_id else None
        )
        if assistant_msg is not None:
            if payload.action == "text":
                blocks = list(assistant_msg.blocks or [])
                blocks.append({"type": "user_reply", "text": (payload.text or "").strip()[:4000]})
                assistant_msg.blocks = blocks
            assistant_msg.status = "streaming"
        run.status = "running"
        run.finished_at = None
        since_seq = int(run.last_seq or 0)
        thread.updated_at = now
        await db.commit()

        run_id = run.id
        assistant_message_id = run.assistant_message_id
        user_message_id = run.user_message_id
        interaction_id = str(inter.id)
        source_agent = inter.source_agent
        interrupt_id = inter.langgraph_interrupt_id
        thread_title = thread.title

    handle = run_manager.get_handle(str(run_id))
    if handle is None:
        handle = run_manager.create_handle(
            str(run_id), str(thread_id), user.id, user.jwt, thread_title, last_seq=since_seq
        )
    else:
        handle.finished = False
        handle.status = "running"
        handle.jwt = user.jwt
        handle.thread_title = thread_title
        handle.last_seq = since_seq
        handle.version += 1

    handle.task = run_manager.spawn(
        run_manager.execute_run(
            handle,
            mode="resume",
            assistant_message_id=assistant_message_id,
            user_message_id=user_message_id,
            interaction_id=interaction_id,
            interaction_status=status,
            interaction_response=response,
            interaction_source_agent=source_agent,
            resume_interrupt_id=interrupt_id,
            resume_value=resume_value,
        )
    )
    return _sse(run_manager.sse_stream(str(run_id), since_seq))


@router.post("/{thread_id}/regenerate")
async def regenerate(
    thread_id: uuid.UUID,
    user: AuthUser = Depends(get_current_user),
):
    async with session_scope() as db:
        thread = await db.scalar(
            select(Thread)
            .where(Thread.id == thread_id, Thread.user_id == user.id)
            .with_for_update()
        )
        if thread is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        await _ensure_no_active_run(db, thread_id)
        await _check_user_limits(db, user)
        await _ensure_balance(user.jwt)

        old_run = await db.scalar(
            select(Run)
            .where(
                Run.thread_id == thread_id,
                Run.status.in_(("completed", "stopped", "failed")),
            )
            .order_by(Run.started_at.desc())
            .limit(1)
        )
        if old_run is None or old_run.assistant_message_id is None:
            raise HTTPException(status_code=409, detail="没有可重新生成的回复")
        old_assistant = await db.get(Message, old_run.assistant_message_id)
        if old_assistant is None:
            raise HTTPException(status_code=409, detail="没有可重新生成的回复")
        user_text = ""
        if old_run.user_message_id:
            old_user_msg = await db.get(Message, old_run.user_message_id)
            if old_user_msg is not None:
                user_text = _user_text_from_blocks(old_user_msg.blocks)
        if not user_text:
            raise HTTPException(status_code=409, detail="没有可重新生成的用户消息")

        # 先标记旧助手消息 superseded（释放 position 唯一索引），再插入新消息
        await db.execute(
            update(Message).where(Message.id == old_assistant.id).values(status="superseded")
        )
        new_assistant_id = uuid.uuid4()
        new_run_id = uuid.uuid4()
        now = _utcnow()
        new_msg = Message(
            id=new_assistant_id,
            thread_id=thread_id,
            user_id=user.id,
            run_id=new_run_id,
            role="assistant",
            blocks=[],
            status="streaming",
            position=old_assistant.position,
        )
        new_run = Run(
            id=new_run_id,
            thread_id=thread_id,
            user_id=user.id,
            kind="regenerate",
            status="running",
            user_message_id=old_run.user_message_id,
            assistant_message_id=new_assistant_id,
            base_checkpoint_id=old_run.base_checkpoint_id,
            last_seq=0,
            usage={},
        )
        thread.updated_at = now
        try:
            db.add(new_run)
            await db.flush()
            db.add(new_msg)
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(status_code=409, detail="当前会话状态冲突，请刷新后重试")
        old_user_message_id = old_run.user_message_id
        base_checkpoint_id = old_run.base_checkpoint_id
        thread_title = thread.title

    handle = run_manager.create_handle(
        str(new_run_id), str(thread_id), user.id, user.jwt, thread_title, last_seq=0
    )
    handle.task = run_manager.spawn(
        run_manager.execute_run(
            handle,
            mode="regenerate",
            assistant_message_id=new_assistant_id,
            user_message_id=old_user_message_id,
            user_text=user_text,
            base_checkpoint_id=base_checkpoint_id,
        )
    )
    return _sse(run_manager.sse_stream(str(new_run_id), 0))


@router.post("/{thread_id}/stop")
async def stop(
    thread_id: uuid.UUID,
    user: AuthUser = Depends(get_current_user),
):
    run_id_str: str | None = None
    async with session_scope() as db:
        await require_thread(db, thread_id, user)
        run = await db.scalar(
            select(Run)
            .where(Run.thread_id == thread_id, Run.status == "running")
            .order_by(Run.started_at.desc())
            .limit(1)
        )
        if run is None:
            raise HTTPException(status_code=409, detail="当前没有正在生成的任务")
        run_id_str = str(run.id)
    handle = run_manager.get_handle(run_id_str)
    if handle is None or handle.task is None or handle.task.done():
        raise HTTPException(status_code=409, detail="当前没有正在生成的任务")
    handle.task.cancel()
    return {"ok": True, "run_id": run_id_str}


@router.get("/{thread_id}/stream")
async def stream(
    thread_id: uuid.UUID,
    run_id: str | None = Query(default=None),
    after_seq: int = Query(default=0, ge=0),
    user: AuthUser = Depends(get_current_user),
):
    async with session_scope() as db:
        await require_thread(db, thread_id, user)
        run = None
        if run_id:
            try:
                run = await db.get(Run, uuid.UUID(run_id))
            except Exception:  # noqa: BLE001
                run = None
            if run is None or run.thread_id != thread_id:
                raise HTTPException(status_code=404, detail="运行记录不存在")
        else:
            run = await db.scalar(
                select(Run)
                .where(Run.thread_id == thread_id)
                .order_by(Run.started_at.desc())
                .limit(1)
            )
            if run is None:
                raise HTTPException(status_code=404, detail="运行记录不存在")
        resolved_run_id = str(run.id)
    return _sse(run_manager.sse_stream(resolved_run_id, after_seq))
