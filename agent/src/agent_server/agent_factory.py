from __future__ import annotations

import logging
from typing import Any

import httpx
from deepagents import (
    GeneralPurposeSubagentProfile,
    HarnessProfile,
    create_deep_agent,
    register_harness_profile,
)
from deepagents.backends import CompositeBackend, FilesystemBackend, StoreBackend
from deepagents.middleware import FilesystemMiddleware
from langchain.agents.middleware import TodoListMiddleware
from langchain_core.tools import BaseTool
from langchain_deepseek import ChatDeepSeek
from langchain_mcp_adapters.client import MultiServerMCPClient

from agent_server.config import settings
from agent_server.engine.ask import build_ask_user_tool
from agent_server.engine.approve import wrap_approval_tool
from agent_server.engine.prompts import (
    REPORT_ANALYST_PROMPT,
    SURVEY_BUILDER_PROMPT,
    WEBPAGE_BUILDER_PROMPT,
    build_system_prompt,
)
from agent_server.engine.tool_meta import ALLOWED_MCP_TOOLS, APPROVAL_ACTIONS, DROP_MCP_TOOLS
from agent_server.rag.search_tool import build_search_help_tool
from agent_server.store import get_saver, get_store
from agent_server.workspace import prepare_thread_workspace

logger = logging.getLogger("agent.factory")

FS_TOOLS = ["ls", "read_file", "write_file", "edit_file", "glob", "grep"]
_profile_registered = False

SUBAGENTS: list[dict[str, Any]] = [
    {
        "name": "survey_builder",
        "description": "创建与编辑问卷、考试（含补充信息提问、保存题目设计、发布/关闭/重新发布审批）",
        "system_prompt": SURVEY_BUILDER_PROMPT,
        "tool_names": [
            "list_surveys",
            "get_survey",
            "create_survey",
            "update_survey",
            "save_design",
            "duplicate_survey",
            "publish_survey",
            "close_survey",
            "reopen_survey",
            "ask_user",
        ],
    },
    {
        "name": "webpage_builder",
        "description": "生成与编辑网页类型的单文件 HTML 页面（含补充信息提问、发布/关闭/重新发布审批）",
        "system_prompt": WEBPAGE_BUILDER_PROMPT,
        "tool_names": [
            "create_webpage",
            "get_webpage_html",
            "save_webpage_html",
            "get_survey",
            "publish_survey",
            "close_survey",
            "reopen_survey",
            "ask_user",
        ],
    },
    {
        "name": "report_analyst",
        "description": "只读的数据分析（频次、交叉分析、文本答案）与 AI 分析报告撰写",
        "system_prompt": REPORT_ANALYST_PROMPT,
        "tool_names": [
            "get_stats",
            "list_responses",
            "get_response",
            "cross_tabulate",
            "list_text_answers",
            "get_report_data",
        ],
    },
]


def _ensure_harness_profile() -> None:
    """关闭 deepagents 自动附加的 general-purpose 子代理（只保留我们定义的 3 个子代理）。"""
    global _profile_registered
    if _profile_registered:
        return
    try:
        register_harness_profile(
            "deepseek",
            HarnessProfile(general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)),
        )
        _profile_registered = True
    except Exception as exc:  # noqa: BLE001
        logger.warning("register_harness_profile failed: %s", exc)


def _mcp_http_client_factory(
    headers: dict[str, str] | None = None,
    timeout: httpx.Timeout | None = None,
    auth: httpx.Auth | None = None,
) -> httpx.AsyncClient:
    # 始终 trust_env=False，避免本机系统代理拦截 localhost MCP 请求
    return httpx.AsyncClient(headers=headers, timeout=timeout, auth=auth, trust_env=False)


async def load_mcp_tools(jwt: str) -> list[BaseTool]:
    connections = {
        "surveystar": {
            "transport": "streamable_http",
            "url": settings.mcp_url,
            "headers": {"Authorization": f"Bearer {jwt}"},
            "httpx_client_factory": _mcp_http_client_factory,
        }
    }
    client = MultiServerMCPClient(connections)
    all_tools = await client.get_tools()
    names = {t.name for t in all_tools}
    missing = [n for n in ALLOWED_MCP_TOOLS if n not in names]
    dropped = sorted(n for n in names if n in DROP_MCP_TOOLS)
    extra = sorted(n for n in names if n not in set(ALLOWED_MCP_TOOLS) | DROP_MCP_TOOLS)
    logger.info("MCP tools loaded=%s dropped=%s extra=%s missing=%s", len(all_tools), dropped, extra, missing)
    return [t for t in all_tools if t.name in ALLOWED_MCP_TOOLS]


def _make_model() -> ChatDeepSeek:
    kwargs: dict[str, Any] = {
        "model": settings.deepseek_model,
        "api_key": settings.deepseek_api_key,
        "api_base": settings.deepseek_base_url,
        "streaming": True,
    }
    return ChatDeepSeek(**kwargs)


async def build_agent(
    *,
    jwt: str,
    user_id: int,
    thread_id: Any,
    usage_tracker: Any,
    callbacks: list,
    model_name: str | None = None,
):
    _ensure_harness_profile()
    workspace = prepare_thread_workspace(user_id, thread_id)

    mcp_list = await load_mcp_tools(jwt)
    mcp_map = {t.name: t for t in mcp_list}

    def build_toolset(agent_name: str, names: list[str]) -> list[BaseTool]:
        out: list[BaseTool] = []
        for name in names:
            if name == "ask_user":
                out.append(build_ask_user_tool(source_agent=agent_name))
                continue
            tool = mcp_map.get(name)
            if tool is None:
                logger.warning("MCP 工具缺失，跳过: %s (agent=%s)", name, agent_name)
                continue
            if name in APPROVAL_ACTIONS:
                out.append(wrap_approval_tool(tool, jwt=jwt, source_agent=agent_name))
            else:
                out.append(tool)
        return out

    main_tools = build_toolset("main", ALLOWED_MCP_TOOLS)
    search_help = build_search_help_tool(usage_tracker)
    main_tools.append(search_help)
    main_tools.append(build_ask_user_tool(source_agent="main"))

    subagent_specs: list[dict[str, Any]] = []
    for spec in SUBAGENTS:
        sub_tools = build_toolset(spec["name"], spec["tool_names"])
        subagent_specs.append(
            {
                "name": spec["name"],
                "description": spec["description"],
                "system_prompt": spec["system_prompt"],
                "tools": sub_tools,
                "skills": ["/skills/"],
            }
        )

    store = get_store()
    default_backend = FilesystemBackend(root_dir=str(workspace), virtual_mode=True)
    routes: dict[str, Any] = {}
    memory_sources: list[str] | None = None
    if settings.memory_enabled:
        routes["/memories/"] = StoreBackend(
            namespace=lambda _rt: ("agent_memory", str(user_id)), store=store
        )
        memory_sources = [f"/memories/{k}.md" for k in settings.memory_key_list]
    backend = CompositeBackend(default=default_backend, routes=routes) if routes else default_backend

    fs_middleware = FilesystemMiddleware(backend=backend, tools=FS_TOOLS)
    for spec in subagent_specs:
        # 子代理共享同一 backend（工作区 + 记忆存储路由），仅限制文件工具白名单
        spec["middleware"] = [FilesystemMiddleware(backend=backend, tools=FS_TOOLS)]

    model = _make_model()
    graph = create_deep_agent(
        model=model,
        tools=main_tools,
        system_prompt=build_system_prompt(),
        middleware=[fs_middleware, TodoListMiddleware()],
        subagents=subagent_specs,
        skills=["/skills/"],
        memory=memory_sources,
        backend=backend,
        checkpointer=get_saver(),
        store=store,
        name="survey-assistant",
    )
    return graph
