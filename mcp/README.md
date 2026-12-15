# surveyStar MCP Server

把 surveyStar 问卷平台的普通问卷、考试、网页、统计分析与 AI 报告数据能力通过 MCP（Streamable HTTP）提供给 Claude Code 等 AI 客户端。

## 架构

```
Claude Code / Codex / WorkBuddy
        │ MCP Streamable HTTP（/mcp）+ Authorization: Bearer svt_xxx
        ▼
  surveystar-mcp（mcp/，独立进程，默认 :8200）
        │ HTTP REST（原样透传用户 Token）
        ▼
  surveyStar 后端（backend/，默认 :8000）
```

- MCP 服务**不连接数据库**、不持有数据库密码或 `JWT_SECRET`。
- 业务规则、权限归属、编辑限制、判分重算全部由后端唯一实现。
- 不提供删除问卷/答卷工具；发布、关闭、重新发布前必须让用户确认。
- Token 在请求头中透传，不解析、不缓存、不记录完整明文。

## 本地运行

先启动后端（端口 8000），再在 `mcp/` 目录启动 MCP 服务：

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
cd mcp
uv sync
# Git Bash
SURVEY_API_BASE=http://127.0.0.1:8000 \
SURVEY_WEB_BASE=http://127.0.0.1:8000 \
uv run uvicorn survey_mcp.server:app --host 127.0.0.1 --port 8200
```

PowerShell：

```powershell
cd mcp
uv sync
$env:SURVEY_API_BASE="http://127.0.0.1:8000"
$env:SURVEY_WEB_BASE="http://127.0.0.1:8000"
uv run uvicorn survey_mcp.server:app --host 127.0.0.1 --port 8200
```

- MCP 端点：`http://127.0.0.1:8200/mcp`
- 健康检查：`http://127.0.0.1:8200/health`

> 请在 `mcp/` 目录下运行，避免项目内 `mcp/` 目录名遮蔽 PyPI 的 `mcp` 包。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `SURVEY_API_BASE` | `http://127.0.0.1:8000` | 后端地址 |
| `SURVEY_WEB_BASE` | `http://127.0.0.1:8000` | 平台公开基地址，用于拼 `public_url`：`{SURVEY_WEB_BASE}/f/{slug}` |
| `MCP_HOST` | `127.0.0.1` | 监听地址（容器内用 `0.0.0.0`） |
| `MCP_PORT` | `8200` | 监听端口 |
| `MCP_PATH` | `/mcp` | MCP 端点路径 |
| `MCP_ALLOWED_HOSTS` | `localhost,127.0.0.1,localhost:*,127.0.0.1:*` | Streamable HTTP Host 白名单；**生产必须加入公网域名**，否则返回 421 |
| `MCP_ALLOWED_ORIGINS` | 空 | 允许的 Origin |
| `LOG_LEVEL` | `info` | 日志级别 |

**不要**在 MCP 服务配置数据库地址、数据库密码或 JWT secret。

## 生成 Token 与配置 Claude Code

1. 启动后端与前端（或构建后由后端托管 `frontend/dist`），登录网页端 → **个人中心 → API Token → 新建**，复制只显示一次的 `svt_...` 完整 Token。
2. 配置 Claude Code（本地联调）：

```bash
claude mcp add --transport http surveystar-local http://127.0.0.1:8200/mcp \
  --header "Authorization: Bearer svt_xxx"
```

或公网部署后：

```bash
claude mcp add --transport http surveystar https://<域名>/mcp \
  --header "Authorization: Bearer svt_xxx"
```

验证：

```bash
claude mcp list
```

3. 安装 Skill（可选但推荐）：

```bash
# Git Bash
mkdir -p ~/.claude/skills
cp -r ../skills/surveystar ~/.claude/skills/
```

```powershell
# PowerShell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force "..\skills\surveystar" "$HOME\.claude\skills\"
```

重启/新开会话后即可用自然语言触发，例如“帮我做一份员工满意度问卷”。

### Codex / WorkBuddy（后续适配）

- Codex：在 `~/.codex/config.toml` 配置远程 MCP（字段以实际版本为准），如：
  ```toml
  [mcp_servers.surveystar]
  url = "https://<域名>/mcp"
  bearer_token_env_var = "SURVEYSTAR_TOKEN"
  ```
- WorkBuddy：在 MCP 设置中添加自定义 HTTP/Streamable HTTP 服务，URL 填 `https://<域名>/mcp`（本地联调 `http://127.0.0.1:8200/mcp`），自定义请求头 `Authorization: Bearer svt_xxx`。
- 两家客户端的实际适配与验证在后续阶段按本文档 7.3 / 7.4 节补充。

## 工具（共 23 个）

| 分类 | 工具 |
|---|---|
| 通用 | `get_me`、`list_surveys`、`get_survey`、`publish_survey`、`close_survey`、`reopen_survey`、`duplicate_survey`、`get_ai_points`、`get_guide` |
| 问卷/考试设计 | `create_survey`、`update_survey`、`save_design` |
| 网页 | `create_webpage`、`get_webpage_html`、`save_webpage_html` |
| 数据/阅卷/导出 | `get_stats`、`list_responses`（`include_answers=true` 原始答卷分页）、`get_response`、`grade_response`、`export_responses` |
| 分析/报告 | `cross_tabulate`、`list_text_answers`、`get_report_data` |

**没有删除工具。**

- `create_survey` / `save_design` 的题目支持 `questions`（JSON 数组）或 `questions_jsonl`（JSONL 文本），二选一；工具描述中已内置完整题型字段速查与示例，常见题目可直接生成，无需先调用 `get_guide`；遇到复杂题型、不确定字段、校验失败或需要更多示例/模板时，再按需调用 `get_guide(topic="question-types")` / `topic="exam"` 查看详版。
- `get_guide` 是**按需参考工具**（非前置必调），支持 `usage`、`question-types`、`exam`、`webpage`、`report` 五个主题，内容来自 `mcp/guides/*.md`，与 `skills/surveystar/references/*.md` 同源；`SKILL.md` 也内置核心题型速查与网页/报告规范。

## 内容同步

修改规范时先改 `skills/surveystar/references/`，再同步到 `mcp/guides/`：

```bash
mkdir -p mcp/guides
cp skills/surveystar/references/usage.md \
   skills/surveystar/references/question-types.md \
   skills/surveystar/references/exam.md \
   skills/surveystar/references/webpage.md \
   skills/surveystar/references/report.md \
   mcp/guides/
```

`mcp/tests/test_guides_sync.py` 会校验五个文件内容逐字节一致。

## 测试

```bash
cd mcp
uv run pytest
```

## 公网部署（预留）

- `Dockerfile` 基于 Python 3.12 + uv 安装依赖并启动 `survey_mcp.server:app`（`MCP_HOST=0.0.0.0`）；容器不配置数据库地址/密码/JWT secret。
- 只在内网暴露 8200，由 nginx 反代 `/mcp`（见方案文档 9.2）；后端 `.env` 设置 `PUBLIC_BASE_URL=https://<域名>`，MCP 设置 `SURVEY_WEB_BASE=https://<域名>` 与 `MCP_ALLOWED_HOSTS`。

## 独立打包运行 stdio？

本期按已确认方案**仅支持远程 Streamable HTTP**，不提供 stdio 模式。
