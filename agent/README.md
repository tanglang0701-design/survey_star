# surveyStar Agent（平台内 AI 助手）

基于 [deepagents](https://github.com/langchain-ai/deepagents) 的独立 AI 助手服务：帮助问答（帮助文档 RAG）、创建/编辑/发布问卷与考试、制作网页、数据分析与 AI 报告；支持 DeepSeek 思考模式流式输出、结构化补充信息卡（`ask_user`）、发布/关闭/重新发布审批（HITL）、3 个子代理与跨会话长期记忆。

详细设计（总体 + 后端 + 前端合并版）见 [`方案与计划/3. agent方案.md`](../方案与计划/3.%20agent方案.md)。

## 架构

```
前端 /agent（三栏工作台）
   │ JWT + SSE（/agent-api）
   ▼
agent 服务（FastAPI :8300，deepagents）
   ├─ DeepSeek deepseek-reasoner（思考模式流式）
   ├─ RAG：百炼 text-embedding-v3 + Qdrant（rag_chunks dense+sparse / rag_parents）+ gte-rerank-v2
   ├─ MCP 20 个动作工具（透传用户 JWT；publish/close/reopen 包审批中断）
   ├─ 本地工具：search_help、ask_user
   ├─ 子代理：survey_builder / webpage_builder / report_analyst（统一中断管道）
   ├─ 长期记忆：MemoryMiddleware + AsyncPostgresStore（按 user_id 命名空间）
   └─ 持久化：PostgreSQL schema `agent`（业务表 + langgraph checkpointer/store）
   ▼
MCP :8200 ──► backend :8000 ──► PostgreSQL（schema survey_star）
```

## 本地运行

依赖顺序：backend(:8000) → MCP(:8200) → agent(:8300) → 前端。

```bash
# 1. 后端（含新增的 POST /api/v1/ai-points/consume 与迁移）
cd backend && uv sync && uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2. MCP
cd mcp && uv sync
SURVEY_API_BASE=http://127.0.0.1:8000 uv run uvicorn survey_mcp.server:app --host 127.0.0.1 --port 8200

# 3. Agent
cd agent && uv sync
uv run python scripts/init_db.py      # 建 schema agent + alembic + langgraph 表（幂等）
uv run python scripts/index_help.py   # 建/增量更新帮助文档向量索引
uv run python scripts/run_server.py   # 启动 :8300（Windows 下自动使用 SelectorEventLoop 兼容 psycopg 异步）

# 4. 前端
cd frontend && npm install && npm run dev   # 代理 /api → 8000，/agent-api → 8300
```

> 不要直接用 `uvicorn agent_server.main:app` 在 Windows 启动：psycopg 异步不支持 ProactorEventLoop，请使用 `scripts/run_server.py`（Linux 下两者等价）。

## 环境变量（`agent/.env`，参考 `.env.example`）

关键项：`DATABASE_URL`（与 backend 同库）、`DB_SCHEMA=agent`、`BACKEND_API_BASE`、`MCP_URL`、`DEEPSEEK_API_KEY`、`BAILIAN_API_KEY`（不要用 `DASHSCOPE_API_KEY`）、`QDRANT_URL`、`QDRANT_API_KEY`、`RERANK_MODEL=gte-rerank-v2`、`TOKENS_PER_POINT`、`MEMORY_ENABLED`。所有 httpx 客户端均 `trust_env=False`，避免本机代理拦截 localhost。

## 计费

每个 run（可能跨多次 `/resume`）结束结算一次：`points = max(1, ceil(weighted_tokens / TOKENS_PER_POINT))`，通过 `POST /api/v1/ai-points/consume`（`ref_type=agent_run, ref_id=run_id` 幂等）扣减；轮前预检余额，余额不足返回 402。

## 主要接口（前缀 `/agent-api`，除 /health 外均需 `Authorization: Bearer <JWT>`）

- `GET /health`
- `GET/POST /threads`、`GET/PATCH/DELETE /threads/{id}`
- `GET /threads/{id}/messages`、`GET /threads/{id}/artifacts`
- `POST /threads/{id}/chat`、`/resume`、`/regenerate`（SSE 流）
- `POST /threads/{id}/stop`、`GET /threads/{id}/stream?after_seq=`（SSE 续读）
- `GET /memory`、`DELETE /memory`、`DELETE /memory/{key}`

SSE 事件：`run_start`、`message_start`、`title`、`thinking_delta`、`text_delta`、`tool_start`、`tool_end`、`artifact`、`citation`、`interaction_request`、`interaction_resolved`、`run_paused`、`run_done`、`error`。

## 测试

```bash
cd agent && uv run pytest                 # 单元测试（RAG 切分、稀疏向量、计费、审批/提问、摘要）
cd agent && uv run python scripts/e2e_test.py          # 基础端到端（帮助问答/会话/记忆，需要四服务运行）
cd agent && uv run python scripts/e2e_test.py --full   # 含子代理创建问卷 + ask_user + 发布审批（较慢，消耗模型额度）
cd frontend && npm run build              # 前端类型检查 + 构建
```
