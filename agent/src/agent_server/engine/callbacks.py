from __future__ import annotations

import logging
import time
from typing import Any

from langchain_core.callbacks import AsyncCallbackHandler

from agent_server.billing import UsageTracker, accumulate_llm_result
from agent_server.engine.assembler import Assembler
from agent_server.engine.tool_meta import (
    DISPLAY_NAMES,
    SUBAGENT_NAMES,
    extract_artifact,
    parse_output_obj,
    summarize_args,
    summarize_result,
    truncate_value,
)

logger = logging.getLogger("agent.callbacks")

MAX_RESULT_BYTES = 8192


def _is_interrupt_error(error: BaseException) -> bool:
    try:
        from langgraph.errors import GraphInterrupt
        if isinstance(error, GraphInterrupt):
            return True
    except Exception:  # noqa: BLE001
        pass
    name = error.__class__.__name__
    if "Interrupt" in name:
        return True
    text = str(error)
    return "(Interrupt(" in text or "GraphInterrupt" in text


def resolve_agent(metadata: dict | None, kwargs: dict | None = None) -> str:
    md = metadata or {}
    for key in ("lc_agent_name", "agent_name", "subagent_name"):
        val = md.get(key)
        if isinstance(val, str) and val in SUBAGENT_NAMES:
            return val
    # 有时元数据里携带 run_name / checkpoint_ns 片段
    for key in ("run_name", "langgraph_node"):
        val = md.get(key)
        if isinstance(val, str):
            for name in SUBAGENT_NAMES:
                if name in val:
                    return name
    return "main"


class AgentCallbackHandler(AsyncCallbackHandler):
    def __init__(self, assembler: Assembler, usage: UsageTracker, max_result_bytes: int = MAX_RESULT_BYTES):
        super().__init__()
        self.assembler = assembler
        self.usage = usage
        self.max_result_bytes = max_result_bytes
        self._calls: dict[str, dict] = {}

    async def on_tool_start(
        self,
        serialized: dict | None,
        input_str: str | None,
        *,
        run_id=None,
        parent_run_id=None,
        tags=None,
        metadata=None,
        inputs=None,
        **kwargs,
    ) -> None:
        try:
            name = (serialized or {}).get("name") or kwargs.get("name") or "tool"
            args = inputs if isinstance(inputs, dict) else {}
            tool_call_id = str(run_id)
            agent = resolve_agent(metadata, kwargs)
            args_summary, args_trim = summarize_args(name, args)
            if name == "ask_user":
                # ask_user 有专门的结构化交互卡片，不重复展示工具步骤
                self._calls[tool_call_id] = {"name": name, "agent": agent, "skip": True}
                return
            self._calls[tool_call_id] = {
                "name": name,
                "agent": agent,
                "start": time.perf_counter(),
            }
            await self.assembler.tool_start(
                tool_call_id,
                name,
                DISPLAY_NAMES.get(name, name),
                agent,
                args_summary,
                args_trim,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("on_tool_start failed: %s", exc)

    async def on_tool_end(self, output: Any, *, run_id=None, **kwargs) -> None:
        try:
            tool_call_id = str(run_id)
            info = self._calls.pop(tool_call_id, None) or {}
            name = info.get("name") or kwargs.get("name") or "tool"
            if info.get("skip") or name == "ask_user":
                return
            agent = info.get("agent") or resolve_agent(kwargs.get("metadata") or {})
            duration_ms = int((time.perf_counter() - info.get("start", time.perf_counter())) * 1000)
            obj = parse_output_obj(output)
            summary = summarize_result(name, output, obj)
            result_trimmed = truncate_value(obj, self.max_result_bytes) if obj is not None else None
            await self.assembler.tool_end(
                tool_call_id,
                "ok",
                agent,
                duration_ms,
                result_summary=summary,
                result=result_trimmed,
            )
            artifact = extract_artifact(name, obj)
            if artifact:
                await self.assembler.add_artifact(artifact)
        except Exception as exc:  # noqa: BLE001
            logger.warning("on_tool_end failed: %s", exc)

    async def on_tool_error(self, error: BaseException, *, run_id=None, **kwargs) -> None:
        try:
            tool_call_id = str(run_id)
            info = self._calls.pop(tool_call_id, None) or {}
            name = info.get("name") or kwargs.get("name") or "tool"
            if info.get("skip") or name == "ask_user":
                return
            agent = info.get("agent") or resolve_agent(kwargs.get("metadata") or {})
            duration_ms = int((time.perf_counter() - info.get("start", time.perf_counter())) * 1000)
            if _is_interrupt_error(error):
                # 审批/补充信息中断不是工具失败：标记为等待用户处理
                await self.assembler.tool_end(
                    tool_call_id,
                    "ok",
                    agent,
                    duration_ms,
                    result_summary="等待用户处理",
                )
                return
            err_text = str(error)[:500]
            await self.assembler.tool_end(
                tool_call_id,
                "error",
                agent,
                duration_ms,
                result_summary="工具执行失败",
                error=err_text,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("on_tool_error failed: %s", exc)

    async def on_llm_end(self, response: Any, *, run_id=None, **kwargs) -> None:
        try:
            accumulate_llm_result(self.usage, response)
        except Exception as exc:  # noqa: BLE001
            logger.warning("on_llm_end usage parse failed: %s", exc)
