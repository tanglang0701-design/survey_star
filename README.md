# surveyStar 问卷平台

> 一个用于学习全栈开发与 AI Agent 工程实践的问卷平台项目：Vue 3 + FastAPI + PostgreSQL + Qdrant + MCP + deepagents。
>
> 支持**普通问卷、考试、网页**的创建与发布，内置基于 deepagents / DeepSeek / RAG 的**平台内 AI 助手**，同时提供独立的 **MCP 服务**与 **Skill**，可让 Claude Code 等外部 AI 客户端直接操作平台。

## 技术栈

| 层次 | 技术 |
| --- | --- |
| **前端** | Vue 3（组合式 API）+ Vite + TypeScript + Pinia + Vue Router + Element Plus + ECharts + wangEditor + vuedraggable + QRCode + marked + DOMPurify |
| **后端** | Python 3.12（uv 管理）+ FastAPI + SQLAlchemy 2.0（异步）+ asyncpg + Alembic + Pydantic v2 + PyJWT + bcrypt + openpyxl + httpx |
| **数据库** | PostgreSQL 16（业务 schema `survey_star`；AI 助手独立 schema `agent`） |
| **AI 助手** | [deepagents](https://github.com/langchain-ai/deepagents)（v0.7）+ LangChain + LangGraph；DeepSeek `deepseek-reasoner`（思考模式）；阿里百炼 `text-embedding-v3` + `gte-rerank-v2`；Qdrant 向量库 |
| **MCP** | Python 3.12 + FastMCP（Streamable HTTP）+ httpx（23 个工具）+ Skill（`skills/surveystar/`） |
| **运行/工程** | uv、npm、pytest、Playwright 冒烟脚本、systemd、nginx、Docker（PostgreSQL / Qdrant 容器） |

## 项目亮点

- **完整问卷业务闭环**：创建 → 设计（15 种题型/组件、考试计分与主观题阅卷、网页 HTML）→ 发布/分享（链接 + 二维码）→ 匿名填写 → 统计图表 → 答卷明细 → 导出 Excel/CSV。
- **平台内 AI 助手（独立 `agent/` 服务）**：
  - 基于 **deepagents** 实现：任务规划（`TodoListMiddleware`）、隔离文件工作区（`FilesystemMiddleware/Backend`）、按需技能加载（`SkillsMiddleware`）、3 个业务子代理（问卷创建/网页生成/报告分析，`SubAgentMiddleware`）、跨会话长期记忆（`MemoryMiddleware` + `AsyncPostgresStore`）；
  - **DeepSeek 思考模式**流式输出思考过程与正文；
  - **帮助文档 RAG**：`help/` 自动切分为父/子块 → 百炼向量 + Qdrant dense/sparse 混合检索 → gte-rerank 重排 → 回答按小节就近给出可点击的帮助文档参考链接；
  - **工具复用 MCP**：20 个动作类工具（创建/编辑/发布、统计分析、导出、报告数据），发布/关闭/重新发布走 **HITL 审批卡**；
  - **结构化补充信息卡**（`ask_user` 向导：单选/多选/其他/跳过/自由文本回复）；
  - **产物卡片 + 右侧实时预览面板**：问卷/考试用真实渲染组件预览，网页用沙箱 iframe；生成成功后自动打开预览；
  - **按实际 token 折算 AI 点数**，轮前预检 + 幂等扣费；
  - 三栏工作台、SSE 流式、断线续读、会话持久化（PostgreSQL `agent` schema + LangGraph checkpointer）。
- **独立 MCP 服务 + Skill**：23 个 MCP 工具覆盖问卷/考试/网页/统计/交叉分析/答卷/阅卷/导出/AI 报告数据集，外部 AI 客户端通过个人 API Token 接入；平台内 AI 助手与外部客户端共用同一工具层。
- **帮助中心即知识库**：`help/` 目录 Markdown + frontmatter 实时渲染（`/help`），同时作为 RAG 语料，新增/修改文档无需重启后端。
- **工程化实践**：异步 SQLAlchemy + Alembic 迁移、JWT 与 API Token 双认证、pydantic-settings 配置、单元/端到端/浏览器冒烟测试、本地开发与服务器部署文档完整。

## 系统架构

```
浏览器（Vue 3 SPA）
   │ 同源 HTTP：/api/*、/agent-api/*（nginx 反向代理；开发模式由 Vite 代理）
   ├──────────────► backend（FastAPI :8000，业务唯一访问数据库的组件）
   │                    ├── /api/v1/*：认证、问卷/考试/网页、填写、统计、导出、AI 点数、帮助文档
   │                    └── PostgreSQL（schema survey_star）
   │
   └──────────────► agent（FastAPI :8300，deepagents AI 助手）
                        ├── LLM：DeepSeek deepseek-reasoner（思考模式）
                        ├── MCP 客户端（langchain-mcp-adapters）──► mcp（FastMCP :8200）──► backend
                        ├── RAG：百炼 embedding/rerank + Qdrant（父/子块、dense+sparse）
                        ├── 本地工具：search_help（RAG）、ask_user（中断交互）
                        ├── 子代理：survey_builder / webpage_builder / report_analyst
                        ├── 工具审批/补充信息：LangGraph interrupt + checkpointer
                        └── PostgreSQL（schema agent：会话/消息/事件/交互/产物 + LangGraph 表）
```

## 功能概览

- **账号**：用户名 + 密码注册、登录、退出、修改密码（JWT）；个人 API Token（`svt_...`，仅存 SHA-256 哈希）。
- **我的问卷**：列表、搜索、按类型/状态筛选、新建、复制、发布/关闭/重新发布、分享弹窗（二维码 + 访问 + 复制）、删除。
- **普通问卷**：15 种题型/组件 —— 单选、多选、下拉选择、填空、多行文本、排序、NPS 量表、日期时间、矩阵填空、矩阵单选、矩阵多选、表格填空、表格下拉框、分页、段落说明。
- **考试**：计分题型（单选/多选/判断/填空/简答）、基础信息题、自动判分、人工阅卷、及格线、限时倒计时与自动交卷、题目/选项乱序、结果页配置、分数分布与正确率统计；修改答案/分值/及格线自动重算历史成绩。
- **网页（展示型页面）**：单文件 HTML（≤1MB）编辑与实时预览，公开访问在沙箱 iframe 中整页渲染。
- **编辑器规则**：题目/选项稳定 ID；已有答卷后只能隐藏题目/选项，不能删除或改题型。
- **统计与导出**：各题型图表、答卷明细、主观题阅卷、删除答卷；导出 Excel / CSV。
- **AI 点数**：余额与流水；AI 助手按 token 折算消费（后端提供幂等扣费接口 `POST /api/v1/ai-points/consume`）。
- **AI 助手**：帮助问答（RAG + 参考链接）、创建/编辑/发布问卷/考试/网页、数据分析与 AI 报告、补充信息卡、审批卡、产物预览、记忆管理、消息复制/停止/重新生成。详见 [help/agent-guide.md](help/agent-guide.md)。
- **帮助中心**：Markdown + frontmatter 文档（`help/`）实时展示，支持搜索与上下篇；同时作为 RAG 知识库。
- **MCP 与 Skill**：`mcp/` 独立服务提供 23 个工具；`skills/surveystar/` 提供操作手册与规范，可在 Claude Code / Codex / WorkBuddy 等客户端使用。

## 目录结构

```
survey_star/
├─ README.md
├─ 方案与计划/
│  ├─ 1. 问卷平台方案.md          # 平台需求与设计
│  ├─ 2. mcp和skill方案.md        # MCP 服务与 Skill 设计
│  ├─ 3. agent方案.md             # AI 助手方案（总体 + 后端 + 前端 + 实现补充）
│  ├─ 4. 本地开发快速开始.md       # 本地开发环境与调试指南
│  └─ 5. 代码部署方案.md          # 服务器部署方案（nginx + systemd + uv）
├─ help/                          # 帮助中心文档（11 篇，同时是 RAG 知识库语料）
├─ skills/surveystar/             # Skill（SKILL.md + references + templates）
├─ backend/                       # FastAPI 后端（uv + Python 3.12）
│  ├─ app/                        # 路由、模型、schema、服务
│  ├─ alembic/                    # 数据库迁移
│  └─ scripts/                    # e2e 测试、演示账号、清理脚本
├─ mcp/                           # 独立 MCP 服务（FastMCP + Streamable HTTP，默认 :8200）
│  ├─ src/survey_mcp/             # 工具注册、题型转换、认证透传、后端客户端
│  ├─ guides/                     # 与 Skill references 同源的指南
│  └─ scripts/ tests/
├─ agent/                         # 平台内 AI 助手（deepagents 独立服务，默认 :8300）
│  ├─ src/agent_server/           # API、引擎（run/事件/审批/ask_user）、RAG、计费、模型/工具装配
│  ├─ alembic/                    # schema agent 迁移
│  └─ scripts/                    # init_db / index_help / run_server / e2e_test
└─ frontend/                      # Vue 3 前端
   ├─ src/views/                  # SurveysView、AgentView、HelpView 等
   ├─ src/components/             # renderer、editor、stats、agent（对话/预览/交互卡）
   ├─ src/stores/ src/api/        # Pinia 与 API 封装（含 SSE 解析）
   └─ scripts/                    # logo/帮助配图生成、浏览器冒烟脚本
```

## 快速开始

更详细的本地开发说明见 [方案与计划/4. 本地开发快速开始.md](方案与计划/4.%20本地开发快速开始.md)，服务器部署见 [方案与计划/5. 代码部署方案.md](方案与计划/5.%20代码部署方案.md)。

### 1. 准备环境变量

- 复制 `backend/.env.example` 为 `backend/.env`，填写 PostgreSQL 连接串、`JWT_SECRET` 等。
- 复制 `agent/.env.example` 为 `agent/.env`，填写：
  - 同一个 PostgreSQL 的连接串（`DATABASE_URL`，经 `search_path=agent` 读写独立 schema）；
  - `DEEPSEEK_API_KEY`（DeepSeek 官方 Key）；
  - `BAILIAN_API_KEY`（阿里百炼 Key，用于 embedding 与 rerank；**不要**用 `DASHSCOPE_API_KEY`，容易与系统环境变量冲突）；
  - `QDRANT_URL`、`QDRANT_API_KEY`（Qdrant 向量库，可用 Docker 本地启动）。
- 所有 `.env` 均已 gitignore，不会被提交。

### 2. 启动后端、MCP 与 Agent

```bash
# 1) 后端 :8000
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2) MCP :8200
cd mcp
uv sync
SURVEY_API_BASE=http://127.0.0.1:8000 \
SURVEY_WEB_BASE=http://127.0.0.1:8000 \
uv run uvicorn survey_mcp.server:app --host 127.0.0.1 --port 8200

# 3) Agent :8300（首次需初始化数据库与 RAG 索引）
cd agent
uv sync
uv run python scripts/init_db.py      # 建 schema agent + alembic + LangGraph 表（幂等）
uv run python scripts/index_help.py   # 帮助文档切分/向量化写入 Qdrant（增量）
uv run python scripts/run_server.py   # Windows 自动切换 SelectorEventLoop；Linux 可用 uvicorn 直接启动
```

### 3. 启动前端

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173，已代理 /api → 8000、/agent-api → 8300
# 或 npm run build 后由 backend 托管并访问 http://127.0.0.1:8000/
```

### 4. 演示账号

- 用户名：`demo`，密码：`demo123456`
- 可用 `cd backend && uv run python scripts/seed_demo.py` 重新创建/重置（如数据库中没有）。

## AI 助手（平台内 `/agent`）

- 入口：顶部导航「AI 助手」Tab；三栏工作台（会话列表 / 对话 / 产物预览面板）。
- 详细使用说明见帮助文档 [help/agent-guide.md](help/agent-guide.md)，技术方案见 [方案与计划/3. agent方案.md](方案与计划/3.%20agent方案.md) 与 [agent/README.md](agent/README.md)。
- 计费：每轮结束按实际 token 折算点数（最低 1 点/轮），通过后端 `POST /api/v1/ai-points/consume` 幂等扣费；余额不足在发送前拦截。

## MCP 服务与 Skill

1. 登录网页端 → 顶部「API Token」→ 新建，复制只显示一次的 `svt_...`。
2. Claude Code 接入（本地 MCP 默认 `http://127.0.0.1:8200/mcp`）：

```bash
claude mcp add --transport http surveystar-local http://127.0.0.1:8200/mcp \
  --header "Authorization: Bearer svt_xxx"
```

3. 可选安装 Skill：

```bash
cp -r skills/surveystar ~/.claude/skills/
```

更多说明见 [mcp/README.md](mcp/README.md) 与帮助文档 [help/mcp-guide.md](help/mcp-guide.md)。

## 测试

```bash
# 后端 e2e（需先启动后端；e2e_mcp_test 还需 MCP）
cd backend && uv run python scripts/e2e_test.py && uv run python scripts/e2e_mcp_test.py

# MCP 单元测试 / e2e
cd mcp && uv run pytest && uv run python scripts/e2e_test.py

# Agent 单元测试 / e2e（e2e 需四服务运行，--full 含子代理/审批）
cd agent && uv run pytest && uv run python scripts/e2e_test.py

# 前端类型检查 + 构建
cd frontend && npm run build
# 浏览器冒烟（需前端已由后端托管）
cd frontend && node scripts/ui_smoke.mjs && node scripts/ui_smoke_extra.mjs && node scripts/ui_smoke_help.mjs
```

## 文档索引

| 文档 | 说明 |
| --- | --- |
| [方案与计划/1. 问卷平台方案.md](方案与计划/1.%20问卷平台方案.md) | 平台需求、数据模型、接口与前端设计 |
| [方案与计划/2. mcp和skill方案.md](方案与计划/2.%20mcp和skill方案.md) | MCP 23 工具、Skill 与认证设计 |
| [方案与计划/3. agent方案.md](方案与计划/3.%20agent方案.md) | AI 助手总体方案、后端详案、前端详案与实现补充 |
| [方案与计划/4. 本地开发快速开始.md](方案与计划/4.%20本地开发快速开始.md) | 本地开发环境、启动、调试与常见问题 |
| [方案与计划/5. 代码部署方案.md](方案与计划/5.%20代码部署方案.md) | 服务器部署架构、步骤与运维 |
| [help/README.md](help/README.md) | 帮助文档维护规范与 RAG 语料接口 |

## 说明与约定

- 后端是业务数据的唯一访问者；前端通过 `/api/v1` 访问后端。AI 助手只读写自己的 `agent` schema，业务操作经 MCP → 后端完成。
- 不提交任何真实密钥、密码或服务器地址：本地/服务器配置统一在 `.env`，示例文件使用占位符。
- 填写者匿名作答：提交后获得访问令牌，考试结果页凭令牌查看。
- 网页类型在无 `same-origin` 的沙箱 iframe 中渲染，脚本/样式可运行但无法读取平台登录态。
- 帮助文档放在 `help/`（Markdown + frontmatter），修改后无需重启后端；AI 助手 RAG 索引通过 `agent/scripts/index_help.py` 增量更新。
- 删除问卷/答卷不提供 MCP 与 AI 助手工具，只能在网页端操作。
- 项目为学习与实践用途，欢迎参考与交流。
