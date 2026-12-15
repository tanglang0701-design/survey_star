from __future__ import annotations

from typing import Any, Literal

from langchain_core.tools import StructuredTool
from langgraph.types import interrupt
from pydantic import BaseModel, Field


class AskOption(BaseModel):
    value: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=300)
    recommended: bool = False


class AskQuestion(BaseModel):
    id: str = Field(min_length=1, max_length=32)
    header: str = Field(default="", max_length=20)
    title: str = Field(min_length=1, max_length=500)
    description: str = Field(default="", max_length=500)
    type: Literal["single", "multi"] = "single"
    options: list[AskOption] = Field(min_length=2, max_length=6)
    allow_other: bool = True
    required: bool = False


class AskUserArgs(BaseModel):
    questions: list[AskQuestion] = Field(min_length=1, max_length=5)


def _format_ask_result(questions: list[AskQuestion], result: Any) -> str:
    if not isinstance(result, dict):
        return f"用户回复：{result}"
    mode = result.get("mode")
    if mode == "skip":
        return "用户跳过了全部问题。请根据合理默认假设继续，并在回复中用一两句话说明你采用的假设。"
    if mode == "text":
        return f"用户直接在对话中回复：{result.get('text') or ''}"
    answers = result.get("answers") or {}
    lines: list[str] = []
    for q in questions:
        ans = answers.get(q.id) or {}
        selected = ans.get("selected") or []
        if not isinstance(selected, list):
            selected = [selected]
        label_map = {o.value: o.label for o in q.options}
        labels = [label_map.get(str(v), str(v)) for v in selected if str(v)]
        other = str(ans.get("other") or "").strip()
        parts: list[str] = []
        if labels:
            parts.append("、".join(labels))
        if other:
            parts.append(f"其他：{other[:500]}")
        if not parts:
            parts.append("（未回答）")
        header = f"{q.header}/" if q.header else ""
        lines.append(f"- {header}{q.title}：{'；'.join(parts)}")
    return "用户回答了以下补充信息：\n" + "\n".join(lines)


def build_ask_user_tool(source_agent: str = "main") -> StructuredTool:
    async def _ask(questions: list[AskQuestion]) -> str:
        normalized: list[AskQuestion] = []
        for q in questions:
            if isinstance(q, dict):
                q = AskQuestion.model_validate(q)
            normalized.append(q)
        if not (1 <= len(normalized) <= 5):
            return "参数错误：questions 数量必须为 1-5 个。"
        seen_ids: set[str] = set()
        for q in normalized:
            if q.id in seen_ids:
                return f"参数错误：问题 id 重复（{q.id}）。"
            seen_ids.add(q.id)
            vals = [o.value for o in q.options]
            if len(set(vals)) != len(vals):
                return f"参数错误：问题 {q.id} 的选项 value 不能重复。"
        result = interrupt(
            {
                "kind": "ask_user",
                "source_agent": source_agent,
                "payload": {
                    "title": "AI 助手需要你补充信息",
                    "questions": [q.model_dump() for q in normalized],
                    "allow_skip_all": True,
                },
            }
        )
        return _format_ask_result(normalized, result)

    return StructuredTool.from_function(
        coroutine=_ask,
        name="ask_user",
        description=(
            "向用户提出 1-5 个结构化补充信息问题（单选/多选，可带选项说明与“其他”自由输入，用户也可全部跳过）。"
            "用于创建/编辑问卷、考试、网页前一次性收集缺失的关键信息（主题、题型、分值、时间地点等）；"
            "不要逐题反复追问。用户会通过卡片或在输入框直接回复，工具返回用户的答案。"
        ),
        args_schema=AskUserArgs,
    )
