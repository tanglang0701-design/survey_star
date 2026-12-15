from __future__ import annotations

import time
from typing import Any, Awaitable, Callable

EmitFn = Callable[[str, dict], Awaitable[None]]


class Assembler:
    """维护助手消息的 blocks 内存模型，并产出与前端一致的 SSE 事件（delta 合并节流）。"""

    def __init__(self, emit: EmitFn, blocks: list | None = None, flush_interval_ms: int = 80):
        self.emit = emit
        self.blocks: list[dict] = list(blocks or [])
        self._delta_buf: list[list] = []  # [[kind, text], ...]
        self._flush_interval = max(0.01, flush_interval_ms / 1000.0)
        self._last_flush = time.monotonic()

    # ---------- 内部 ----------
    def _buffer_delta(self, kind: str, delta: str) -> None:
        if not delta:
            return
        if self._delta_buf and self._delta_buf[-1][0] == kind:
            self._delta_buf[-1][1] += delta
        else:
            self._delta_buf.append([kind, delta])

    def _finish_thinking(self) -> None:
        for blk in reversed(self.blocks):
            if blk.get("type") == "thinking":
                if not blk.get("done"):
                    blk["done"] = True
                break
            break

    async def flush_deltas(self) -> None:
        if not self._delta_buf:
            return
        buf = self._delta_buf
        self._delta_buf = []
        self._last_flush = time.monotonic()
        for kind, text in buf:
            if not text:
                continue
            await self.emit(kind, {"delta": text})

    async def _maybe_flush_time(self) -> None:
        if self._delta_buf and (time.monotonic() - self._last_flush) >= self._flush_interval:
            await self.flush_deltas()

    # ---------- 产物 ----------
    async def add_thinking(self, delta: str) -> None:
        if not delta:
            return
        last = self.blocks[-1] if self.blocks else None
        if last and last.get("type") == "thinking" and not last.get("done"):
            last["text"] = last.get("text", "") + delta
        else:
            self._finish_thinking()
            self.blocks.append({"type": "thinking", "text": delta, "done": False})
        self._buffer_delta("thinking_delta", delta)

    async def add_text(self, delta: str) -> None:
        if not delta:
            return
        last = self.blocks[-1] if self.blocks else None
        if last and last.get("type") == "thinking":
            self._finish_thinking()
            last = None
        if last and last.get("type") == "text":
            last["text"] = last.get("text", "") + delta
        else:
            self.blocks.append({"type": "text", "text": delta})
        self._buffer_delta("text_delta", delta)

    async def tool_start(
        self,
        tool_call_id: str,
        name: str,
        display_name: str,
        agent: str,
        args_summary: str = "",
        args: Any = None,
    ) -> None:
        await self.flush_deltas()
        self._finish_thinking()
        self.blocks.append(
            {
                "type": "tool",
                "id": tool_call_id,
                "name": name,
                "displayName": display_name,
                "agent": agent,
                "argsSummary": args_summary,
                "args": args,
                "status": "running",
            }
        )
        await self.emit(
            "tool_start",
            {
                "tool_call_id": tool_call_id,
                "name": name,
                "display_name": display_name,
                "agent": agent,
                "args_summary": args_summary,
                "args": args,
            },
        )

    async def tool_end(
        self,
        tool_call_id: str,
        status: str,
        agent: str,
        duration_ms: int,
        result_summary: str = "",
        result: Any = None,
        error: str | None = None,
    ) -> None:
        await self.flush_deltas()
        for blk in reversed(self.blocks):
            if blk.get("type") == "tool" and blk.get("id") == tool_call_id:
                blk["status"] = status
                blk["durationMs"] = duration_ms
                blk["resultSummary"] = result_summary
                if result is not None:
                    blk["result"] = result
                if error:
                    blk["error"] = error
                break
        payload: dict[str, Any] = {
            "tool_call_id": tool_call_id,
            "status": status,
            "agent": agent,
            "duration_ms": duration_ms,
            "result_summary": result_summary,
        }
        if result is not None:
            payload["result"] = result
        if error:
            payload["error"] = error
        await self.emit("tool_end", payload)

    async def add_artifact(self, artifact: dict) -> None:
        await self.flush_deltas()
        survey_id = artifact.get("survey_id")
        for blk in self.blocks:
            if blk.get("type") == "artifact" and (blk.get("artifact") or {}).get("survey_id") == survey_id:
                blk["artifact"] = artifact
                break
        else:
            self.blocks.append({"type": "artifact", "artifact": artifact})
        await self.emit("artifact", {"artifact": artifact})

    async def add_citation(self, citations: list[dict]) -> None:
        await self.flush_deltas()
        if not citations:
            return
        self.blocks.append({"type": "citation", "citations": citations})
        await self.emit("citation", {"citations": citations})

    async def add_interaction(self, interaction: dict) -> None:
        await self.flush_deltas()
        self.blocks.append({"type": "interaction", "interaction": interaction})
        await self.emit(
            "interaction_request",
            {
                "interaction_id": interaction["id"],
                "kind": interaction["kind"],
                "source_agent": interaction.get("source_agent") or "main",
                "payload": interaction["payload"],
            },
        )

    async def resolve_interaction(
        self,
        interaction_id: str,
        status: str,
        response: dict | None,
        source_agent: str = "main",
        run_id: str | None = None,
    ) -> None:
        await self.flush_deltas()
        for blk in reversed(self.blocks):
            if blk.get("type") == "interaction" and (blk.get("interaction") or {}).get("id") == interaction_id:
                inter = blk["interaction"]
                inter["status"] = status
                if response is not None:
                    inter["response"] = response
                break
        payload = {
            "interaction_id": interaction_id,
            "status": status,
            "response": response,
            "source_agent": source_agent,
        }
        if run_id:
            payload["run_id"] = run_id
        await self.emit("interaction_resolved", payload)

    async def add_error_block(self, code: str, message: str) -> None:
        await self.flush_deltas()
        self.blocks.append({"type": "error", "code": code, "message": message})
