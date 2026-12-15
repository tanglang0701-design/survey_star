from __future__ import annotations

import json
import logging
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from langgraph.types import interrupt

from agent_server import backend_client
from agent_server.engine.tool_meta import APPROVAL_ACTIONS, build_approval_payload

logger = logging.getLogger("agent.approve")


def _result_to_str(result: Any) -> str:
    if isinstance(result, str):
        return result
    if hasattr(result, "content") and not isinstance(result, (dict, list)):
        content = getattr(result, "content")
        if isinstance(content, str):
            return content
        return json.dumps(content, ensure_ascii=False, default=str)
    try:
        return json.dumps(result, ensure_ascii=False, default=str)
    except Exception:  # noqa: BLE001
        return str(result)


def wrap_approval_tool(
    orig_tool: BaseTool, jwt: str, source_agent: str = "main"
) -> BaseTool:
    """给 publish/close/reopen 包一层中断审批（同名同描述同参数 schema）。"""
    action = APPROVAL_ACTIONS[orig_tool.name]

    async def _run(**kwargs) -> str:
        survey_id = kwargs.get("survey_id")
        detail = None
        try:
            sid = int(survey_id)  # type: ignore[arg-type]
        except Exception:  # noqa: BLE001
            sid = None
        if sid is not None:
            detail = await backend_client.get_survey(jwt, sid)
        payload = build_approval_payload(action, detail or ({"id": sid} if sid is not None else {}))
        decision = interrupt(
            {
                "kind": "approval",
                "source_agent": source_agent,
                "payload": payload,
            }
        )
        approved = False
        if isinstance(decision, dict):
            approved = bool(decision.get("approved"))
        else:
            approved = bool(decision)
        if not approved:
            return (
                "用户拒绝了这个操作。不要再次调用该工具，除非用户明确重新要求；"
                "请向用户说明操作已取消并询问下一步。"
            )
        result = await orig_tool.ainvoke(kwargs)
        return _result_to_str(result)

    return StructuredTool(
        name=orig_tool.name,
        description=orig_tool.description,
        args_schema=orig_tool.args_schema,
        coroutine=_run,
        metadata={"approval_wrapped": True, "source_agent": source_agent},
    )
