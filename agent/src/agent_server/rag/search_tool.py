from __future__ import annotations

import logging
from typing import Any

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from agent_server.rag.retriever import search_help_docs

logger = logging.getLogger("agent.rag.search_tool")


class SearchHelpArgs(BaseModel):
    query: str = Field(description="要检索的帮助文档问题或关键词（中文）")
    top_k: int = Field(default=4, ge=1, le=8, description="返回的帮助文档片段数量，默认 4")


def build_search_help_tool(usage_tracker: Any = None) -> StructuredTool:
    async def _search(query: str, top_k: int = 4) -> str:
        try:
            results = await search_help_docs(query, top_k=top_k, usage_tracker=usage_tracker)
        except Exception as exc:  # noqa: BLE001
            logger.warning("search_help 检索失败，降级：%s", exc)
            return "帮助文档检索暂时不可用。请直接基于已有知识回答，并建议用户查看帮助中心 /help。"
        if not results:
            return "没有检索到相关的帮助文档片段。可以换个说法再检索一次，或直接建议用户查看帮助中心 /help。"

        citations = [r.citation for r in results]
        try:
            from langgraph.config import get_stream_writer

            writer = get_stream_writer()
            writer({"type": "citation", "citations": citations})
        except Exception:  # noqa: BLE001
            pass

        parts: list[str] = []
        for idx, r in enumerate(results, start=1):
            c = r.citation
            parts.append(f"[{idx}] {c['section']}（来源：[{c['title']}]({c['slug']})）\n{r.content}")
        parts.append(
            "引用要求：请把回答分成小节或要点，按部分就近标注来源——在每个小节/要点的末尾单独一行写"
            "「参考：[文档标题](/help/文档id)」，只标该部分实际用到的文档（不要把所有链接统一堆在回答最后）。"
            "链接必须使用上面给出的来源路径。"
        )
        return "\n\n".join(parts)

    return StructuredTool.from_function(
        coroutine=_search,
        name="search_help",
        description=(
            "检索 surveyStar 平台帮助文档（功能说明、使用方法、操作规则、题型/考试/发布/统计/导出/帮助中心等）。"
            "当用户询问平台怎么用、有什么功能或规则时，先调用本工具检索，再依据返回结果回答，并在回答中说明来源文档。"
        ),
        args_schema=SearchHelpArgs,
    )
