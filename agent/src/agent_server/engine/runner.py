from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from langchain_core.messages import AIMessageChunk, HumanMessage
from langgraph.types import Command
from sqlalchemy import select, text

from agent_server import agent_factory
from agent_server.billing import UsageTracker, settle_billing
from agent_server.config import settings
from agent_server.db import session_scope
from agent_server.engine.assembler import Assembler
from agent_server.engine.callbacks import AgentCallbackHandler
from agent_server.engine.events import TERMINAL_STATUSES, encode_ping, encode_sse
from agent_server.models import Event, Interaction, Message, Run, Thread

logger = logging.getLogger("agent.runner")


@dataclass
class RunHandle:
    run_id: str
    thread_id: str
    user_id: int
    jwt: str
    thread_title: str
    condition: asyncio.Condition = field(default_factory=asyncio.Condition)
    emit_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    version: int = 0
    last_seq: int = 0
    finished: bool = False
    status: str = "running"
    task: asyncio.Task | None = None
    started_monotonic: float = field(default_factory=time.monotonic)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _extract_reasoning(chunk: Any) -> str:
    ak = getattr(chunk, "additional_kwargs", None) or {}
    r = ak.get("reasoning_content")
    if isinstance(r, str) and r:
        return r
    content = getattr(chunk, "content", None)
    if isinstance(content, list):
        parts: list[str] = []
        for b in content:
            if isinstance(b, dict) and b.get("type") in ("reasoning", "thinking"):
                v = b.get("text") or b.get("thinking")
                if isinstance(v, str):
                    parts.append(v)
        return "".join(parts)
    return ""


def _extract_text(chunk: Any) -> str:
    content = getattr(chunk, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for b in content:
            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str):
                parts.append(b["text"])
            elif isinstance(b, str):
                parts.append(b)
        return "".join(parts)
    return ""


def _collect_interrupts_from_state(state: Any) -> list[Any]:
    found: dict[str, Any] = {}
    tasks = getattr(state, "tasks", None) or []
    for task in tasks:
        for intr in getattr(task, "interrupts", None) or ():
            iid = getattr(intr, "id", None) or id(intr)
            found[str(iid)] = intr
    return list(found.values())


class RunManager:
    def __init__(self) -> None:
        self.handles: dict[str, RunHandle] = {}
        self._tasks: set[asyncio.Task] = set()
        self._user_timestamps: dict[int, list[float]] = defaultdict(list)

    # ---------------- handle 管理 ----------------
    def get_handle(self, run_id: str) -> RunHandle | None:
        return self.handles.get(run_id)

    def get_handle_by_thread(self, thread_id: str) -> RunHandle | None:
        for h in reversed(list(self.handles.values())):
            if h.thread_id == thread_id:
                return h
        return None

    def create_handle(
        self, run_id: str, thread_id: str, user_id: int, jwt: str, thread_title: str, last_seq: int = 0
    ) -> RunHandle:
        h = RunHandle(
            run_id=run_id,
            thread_id=thread_id,
            user_id=user_id,
            jwt=jwt,
            thread_title=thread_title,
            last_seq=last_seq,
        )
        self.handles[run_id] = h
        return h

    def spawn(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self._tasks.add(task)

        def _done(t: asyncio.Task) -> None:
            self._tasks.discard(t)

        task.add_done_callback(_done)
        return task

    def check_rate_limit(self, user_id: int) -> bool:
        now = time.monotonic()
        arr = [t for t in self._user_timestamps[user_id] if now - t < 60]
        if len(arr) >= settings.rate_limit_messages_per_minute:
            self._user_timestamps[user_id] = arr
            return False
        arr.append(now)
        self._user_timestamps[user_id] = arr
        return True

    async def shutdown(self) -> None:
        for task in list(self._tasks):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)
        self._tasks.clear()

    # ---------------- 事件写入/通知 ----------------
    async def emit(self, handle: RunHandle, event_type: str, payload: dict[str, Any]) -> None:
        try:
            schema = settings.db_schema
            payload_json = json.dumps(payload or {}, ensure_ascii=False, default=str)
            async with handle.emit_lock:
                async with session_scope() as db:
                    # 单条 SQL 完成：runs.last_seq+1、插入事件并返回 seq（减少远程 PG 往返次数）
                    stmt = text(
                        "WITH upd AS ("
                        f"UPDATE {schema}.runs SET last_seq = last_seq + 1 "
                        "WHERE id = :rid RETURNING id, thread_id, last_seq"
                        f") INSERT INTO {schema}.events (run_id, thread_id, seq, type, payload) "
                        "SELECT id, thread_id, last_seq, :etype, CAST(:payload AS jsonb) FROM upd "
                        "RETURNING seq"
                    )
                    row = await db.execute(
                        stmt,
                        {
                            "rid": uuid.UUID(handle.run_id),
                            "etype": event_type,
                            "payload": payload_json,
                        },
                    )
                    seq = row.scalar_one_or_none()
                    await db.commit()
                if seq is not None:
                    handle.last_seq = int(seq)
        except Exception as exc:  # noqa: BLE001
            logger.warning("emit event failed run=%s type=%s: %s", handle.run_id, event_type, exc)
        handle.version += 1
        async with handle.condition:
            handle.condition.notify_all()

    async def mark_finished(self, handle: RunHandle, status: str) -> None:
        handle.status = status
        handle.finished = True
        handle.version += 1
        async with handle.condition:
            handle.condition.notify_all()

    async def sse_stream(self, run_id: str, after_seq: int = 0) -> AsyncIterator[str]:
        """从事件日志按 seq 顺序推送 SSE 帧；终态/暂停且事件耗尽后结束。"""
        handle = self.handles.get(run_id)
        try:
            run_uuid = uuid.UUID(run_id)
        except Exception:  # noqa: BLE001
            return
        last_sent = time.monotonic()
        while True:
            async with session_scope() as db:
                rows = list(
                    await db.scalars(
                        select(Event)
                        .where(Event.run_id == run_uuid, Event.seq > after_seq)
                        .order_by(Event.seq.asc())
                        .limit(200)
                    )
                )
            if rows:
                for row in rows:
                    yield encode_sse(row.seq, row.type, row.payload or {})
                    after_seq = row.seq
                    last_sent = time.monotonic()
                continue

            async with session_scope() as db:
                run = await db.get(Run, run_uuid)
                if run is None:
                    return
                run_status = run.status
                more = await db.scalar(
                    select(Event.id)
                    .where(Event.run_id == run_uuid, Event.seq > after_seq)
                    .limit(1)
                )
            if more is not None:
                continue
            if run_status in TERMINAL_STATUSES or run_status == "waiting_input":
                return

            if handle is not None:
                seen = handle.version
                elapsed = time.monotonic() - last_sent
                remaining = settings.sse_heartbeat_seconds - elapsed
                if remaining <= 0:
                    yield encode_ping()
                    last_sent = time.monotonic()
                    continue
                async with handle.condition:
                    if handle.version == seen and not handle.finished:
                        try:
                            await asyncio.wait_for(handle.condition.wait(), timeout=min(remaining, 1.0))
                        except asyncio.TimeoutError:
                            pass
            else:
                await asyncio.sleep(0.3)
                if time.monotonic() - last_sent >= settings.sse_heartbeat_seconds:
                    yield encode_ping()
                    last_sent = time.monotonic()

    # ---------------- 执行任务 ----------------
    async def execute_run(
        self,
        handle: RunHandle,
        *,
        mode: str,  # chat | regenerate | resume
        assistant_message_id: uuid.UUID,
        user_message_id: uuid.UUID | None = None,
        user_text: str | None = None,
        base_checkpoint_id: str | None = None,
        title_event: str | None = None,
        interaction_id: str | None = None,
        interaction_status: str | None = None,
        interaction_response: dict | None = None,
        interaction_source_agent: str = "main",
        resume_interrupt_id: str | None = None,
        resume_value: Any = None,
    ) -> None:
        thread_uuid = uuid.UUID(handle.thread_id)
        message_uuid = assistant_message_id
        usage = UsageTracker()
        assembler: Assembler | None = None
        flush_task: asyncio.Task | None = None

        async with session_scope() as db:
            msg = await db.get(Message, message_uuid)
            thread = await db.get(Thread, thread_uuid)
            existing_blocks = list(msg.blocks or []) if msg is not None else []
            thread_title = thread.title if thread is not None else (handle.thread_title or "新会话")

        async def persist_blocks() -> None:
            try:
                async with session_scope() as db:
                    m = await db.get(Message, message_uuid)
                    if m is not None and assembler is not None:
                        m.blocks = list(assembler.blocks)
                        await db.commit()
            except Exception as exc:  # noqa: BLE001
                logger.warning("persist blocks failed: %s", exc)

        assembler = Assembler(
            emit=lambda t, p: self.emit(handle, t, p),
            blocks=existing_blocks,
            flush_interval_ms=settings.event_flush_ms,
        )
        cb = AgentCallbackHandler(assembler, usage, settings.max_tool_result_bytes)

        async def flush_loop() -> None:
            last_persist = time.monotonic()
            try:
                while True:
                    await asyncio.sleep(max(0.02, settings.event_flush_ms / 1000.0))
                    await assembler.flush_deltas()
                    if time.monotonic() - last_persist >= settings.message_flush_ms / 1000.0:
                        last_persist = time.monotonic()
                        await persist_blocks()
            except asyncio.CancelledError:
                raise

        async def finalize(status: str, msg_status: str, error: dict | None = None) -> dict:
            await assembler.flush_deltas()
            usage_dict = usage.to_dict()
            billing = await settle_billing(handle.jwt, handle.run_id, thread_title, usage_dict)
            async with session_scope() as db:
                run = await db.get(Run, uuid.UUID(handle.run_id))
                msg = await db.get(Message, message_uuid)
                if run is not None:
                    run.status = status
                    run.finished_at = _utcnow()
                    run.usage = usage_dict
                    run.points = billing.get("points")
                    run.billing_status = billing.get("billing_status")
                    if error:
                        run.error = error
                if msg is not None:
                    msg.status = msg_status
                    msg.usage = usage_dict
                    msg.blocks = list(assembler.blocks)
                await db.commit()
            payload: dict[str, Any] = {
                "run_id": handle.run_id,
                "message_id": str(message_uuid),
                "status": status,
                "usage": usage_dict,
                "points": billing.get("points") or None,
                "balance": billing.get("balance"),
            }
            if billing.get("billing_warning"):
                payload["billing_warning"] = billing["billing_warning"]
            if error:
                payload["error"] = error
            await self.emit(handle, "run_done", payload)
            await self.mark_finished(handle, status)
            return payload

        try:
            if mode != "resume":
                await self.emit(
                    handle,
                    "run_start",
                    {
                        "run_id": handle.run_id,
                        "thread_id": handle.thread_id,
                        "user_message_id": str(user_message_id) if user_message_id else None,
                        "message_id": str(message_uuid),
                    },
                )
                await self.emit(
                    handle, "message_start", {"run_id": handle.run_id, "message_id": str(message_uuid)}
                )
                if title_event:
                    await self.emit(
                        handle, "title", {"thread_id": handle.thread_id, "title": title_event}
                    )
            else:
                if interaction_id:
                    await assembler.resolve_interaction(
                        interaction_id,
                        interaction_status or "submitted",
                        interaction_response,
                        interaction_source_agent,
                        run_id=handle.run_id,
                    )

            graph = await agent_factory.build_agent(
                jwt=handle.jwt,
                user_id=handle.user_id,
                thread_id=thread_uuid,
                usage_tracker=usage,
                callbacks=[cb],
                model_name=None,
            )

            config: dict[str, Any] = {
                "configurable": {"thread_id": str(thread_uuid)},
                "callbacks": [cb],
                "recursion_limit": settings.llm_recursion_limit,
            }
            if base_checkpoint_id:
                config["configurable"]["checkpoint_id"] = base_checkpoint_id

            if mode == "resume":
                if resume_interrupt_id:
                    input_value = Command(resume={resume_interrupt_id: resume_value})
                else:
                    input_value = Command(resume=resume_value)
            else:
                input_value = {
                    "messages": [
                        HumanMessage(content=user_text or "", id=str(user_message_id or message_uuid))
                    ]
                }

            # 启动前探活共享 checkpointer 连接（池内旧连接可能已被远端断开），最多重试一次
            from agent_server.store import get_saver

            for attempt in range(2):
                try:
                    await get_saver().aget_tuple(
                        {"configurable": {"thread_id": str(thread_uuid)}}
                    )
                    break
                except Exception as probe_exc:  # noqa: BLE001
                    logger.warning(
                        "checkpointer precheck failed (attempt %s): %s", attempt + 1, probe_exc
                    )
                    if attempt == 1:
                        raise
                    await asyncio.sleep(0.3)

            flush_task = asyncio.create_task(flush_loop())
            collected_interrupts: dict[str, Any] = {}

            async for chunk in graph.astream(
                input_value, config, stream_mode=["messages", "updates", "custom"]
            ):
                if not isinstance(chunk, (tuple, list)) or len(chunk) != 2:
                    continue
                stream_mode, data = chunk
                if stream_mode == "messages":
                    if not isinstance(data, (tuple, list)) or len(data) < 1:
                        continue
                    message_chunk, _metadata = data[0], data[1] if len(data) > 1 else {}
                    if isinstance(message_chunk, AIMessageChunk):
                        reasoning = _extract_reasoning(message_chunk)
                        if reasoning:
                            await assembler.add_thinking(reasoning)
                        text = _extract_text(message_chunk)
                        if text:
                            await assembler.add_text(text)
                elif stream_mode == "updates":
                    if isinstance(data, dict) and "__interrupt__" in data:
                        for intr in data.get("__interrupt__") or ():
                            iid = str(getattr(intr, "id", None) or id(intr))
                            collected_interrupts[iid] = intr
                elif stream_mode == "custom":
                    if isinstance(data, dict) and data.get("type") == "citation":
                        await assembler.add_citation(data.get("citations") or [])

            await assembler.flush_deltas()

            # 兜底：从 graph state 再检查一次待处理中断
            try:
                state = await graph.aget_state(config)
                for intr in _collect_interrupts_from_state(state):
                    iid = str(getattr(intr, "id", None) or id(intr))
                    collected_interrupts.setdefault(iid, intr)
            except Exception as exc:  # noqa: BLE001
                logger.warning("aget_state failed: %s", exc)

            if collected_interrupts:
                await self._handle_interrupts(
                    handle,
                    message_uuid,
                    assembler,
                    list(collected_interrupts.values()),
                )
                return

            await finalize("completed", "done")
        except asyncio.CancelledError:
            if flush_task is not None:
                flush_task.cancel()
                try:
                    await flush_task
                except (asyncio.CancelledError, Exception):
                    pass
                flush_task = None
            try:
                fin = asyncio.create_task(finalize("stopped", "stopped"))
                try:
                    await asyncio.shield(fin)
                except asyncio.CancelledError:
                    await fin
            except Exception as exc:  # noqa: BLE001
                logger.warning("finalize cancelled failed: %s", exc)
                await self.mark_finished(handle, "stopped")
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("run failed run=%s: %s", handle.run_id, exc)
            try:
                raw_msg = str(exc) or exc.__class__.__name__
                db_markers = (
                    "server closed the connection",
                    "consuming input failed",
                    "connection is closed",
                    "connection was closed",
                    "ConnectionDoesNotExistError",
                    "connection_lost",
                    "terminating connection",
                )
                is_db_error = (
                    exc.__class__.__name__ in ("OperationalError", "InterfaceError", "ConnectionDoesNotExistError")
                    or any(m in raw_msg for m in db_markers)
                )
                if is_db_error:
                    code = "db_error"
                    err_msg = "数据库连接中断，请点击「重新生成」重试"
                else:
                    code = "internal_error"
                    err_msg = raw_msg[:500]
                await assembler.add_error_block(code, err_msg)
                await self.emit(
                    handle,
                    "error",
                    {"code": code, "message": err_msg, "retryable": True},
                )
                await finalize("failed", "error", {"code": code, "message": err_msg})
            except Exception as fin_exc:  # noqa: BLE001
                logger.warning("finalize failed error=%s", fin_exc)
                await self.mark_finished(handle, "failed")
        finally:
            if flush_task is not None:
                flush_task.cancel()
                try:
                    await flush_task
                except (asyncio.CancelledError, Exception):
                    pass

    async def _handle_interrupts(
        self,
        handle: RunHandle,
        assistant_message_id: uuid.UUID,
        assembler: Assembler,
        interrupts: list[Any],
    ) -> None:
        """一次暂停只登记一个待处理中断（串行交互）；多个中断时恢复后逐个处理。"""
        if not interrupts:
            await self.mark_finished(handle, "failed")
            return
        if len(interrupts) > 1:
            logger.warning("同一 run 存在多个 pending interrupt，先处理第一个：count=%s", len(interrupts))
        intr = interrupts[0]
        value = getattr(intr, "value", None)
        if not isinstance(value, dict):
            value = {"kind": "approval", "payload": value if isinstance(value, dict) else {"title": "确认操作"}}
        kind = str(value.get("kind") or "approval")
        source_agent = str(value.get("source_agent") or "main")
        payload = value.get("payload") or {}
        lg_intr_id = getattr(intr, "id", None)
        interaction_id = uuid.uuid4()

        async with session_scope() as db:
            db.add(
                Interaction(
                    id=interaction_id,
                    thread_id=uuid.UUID(handle.thread_id),
                    run_id=uuid.UUID(handle.run_id),
                    message_id=assistant_message_id,
                    kind=kind,
                    source_agent=source_agent,
                    langgraph_interrupt_id=str(lg_intr_id) if lg_intr_id is not None else None,
                    payload=payload,
                    status="pending",
                )
            )
            await db.commit()

        interaction_dict = {
            "id": str(interaction_id),
            "kind": kind,
            "source_agent": source_agent,
            "status": "pending",
            "payload": payload,
            "created_at": _utcnow().isoformat(),
        }
        await assembler.add_interaction(interaction_dict)
        await assembler.flush_deltas()
        await self.emit(
            handle,
            "run_paused",
            {"run_id": handle.run_id, "interaction_id": str(interaction_id)},
        )
        # 事件全部写入后再把 run/message 置为 waiting_input，避免 SSE 在事件写入前看到状态后提前关闭
        async with session_scope() as db:
            run = await db.get(Run, uuid.UUID(handle.run_id))
            msg = await db.get(Message, assistant_message_id)
            if run is not None:
                run.status = "waiting_input"
            if msg is not None:
                msg.blocks = list(assembler.blocks)
                msg.status = "waiting_input"
            await db.commit()
        await self.mark_finished(handle, "waiting_input")


run_manager = RunManager()


async def recover_stale_runs() -> None:
    """服务启动恢复：把 running 的 run 标记失败并写入 run_done，waiting_input 保留可续跑。"""
    now = _utcnow()
    async with session_scope() as db:
        runs = list(await db.scalars(select(Run).where(Run.status == "running")))
        for run in runs:
            err = {"code": "server_restart", "message": "服务重启，本轮生成已中断，可点击重新生成"}
            run.status = "failed"
            run.error = err
            run.finished_at = now
            if run.assistant_message_id:
                msg = await db.get(Message, run.assistant_message_id)
                if msg is not None:
                    blocks = list(msg.blocks or [])
                    blocks.append({"type": "error", "code": "server_restart", "message": err["message"]})
                    msg.blocks = blocks
                    msg.status = "error"
            seq = int(run.last_seq or 0) + 1
            run.last_seq = seq
            db.add(
                Event(
                    run_id=run.id,
                    thread_id=run.thread_id,
                    seq=seq,
                    type="run_done",
                    payload={
                        "run_id": str(run.id),
                        "message_id": str(run.assistant_message_id) if run.assistant_message_id else None,
                        "status": "failed",
                        "usage": run.usage or {},
                        "points": None,
                        "balance": None,
                        "error": err,
                    },
                )
            )
        if runs:
            await db.commit()
            logger.info("recovered %s stale running runs", len(runs))


async def cleanup_stale_waiting() -> int:
    """清理超时未处理的挂起交互：run → cancelled，interaction → expired。"""
    from datetime import timedelta

    from sqlalchemy import update

    cutoff = _utcnow() - timedelta(hours=settings.stale_waiting_hours)
    async with session_scope() as db:
        pending = list(
            await db.scalars(
                select(Interaction).where(
                    Interaction.status == "pending", Interaction.created_at < cutoff
                )
            )
        )
        for inter in pending:
            await db.execute(
                update(Interaction)
                .where(Interaction.id == inter.id, Interaction.status == "pending")
                .values(status="expired", resolved_at=_utcnow())
            )
            run = await db.get(Run, inter.run_id)
            if run is not None and run.status == "waiting_input":
                run.status = "cancelled"
                run.finished_at = _utcnow()
                if run.assistant_message_id:
                    msg = await db.get(Message, run.assistant_message_id)
                    if msg is not None:
                        msg.status = "stopped"
                        blocks = list(msg.blocks or [])
                        for blk in blocks:
                            if blk.get("type") == "interaction" and (blk.get("interaction") or {}).get("id") == str(inter.id):
                                blk["interaction"]["status"] = "expired"
                        msg.blocks = blocks
                seq = int(run.last_seq or 0) + 1
                run.last_seq = seq
                db.add(
                    Event(
                        run_id=run.id,
                        thread_id=run.thread_id,
                        seq=seq,
                        type="run_done",
                        payload={
                            "run_id": str(run.id),
                            "message_id": str(run.assistant_message_id) if run.assistant_message_id else None,
                            "status": "stopped",
                            "usage": run.usage or {},
                            "points": None,
                            "balance": None,
                        },
                    )
                )
        if pending:
            await db.commit()
    return len(pending)
