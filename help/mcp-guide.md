---
title: MCP 与 Skill 使用指南
summary: 使用个人 API Token 将 surveyStar 接入 Claude Code 等 AI 客户端，通过 MCP 创建问卷/考试/网页、查看统计、阅卷、导出，并生成 AI 分析报告。
order: 10
tags: MCP, API Token, Skill, AI, Claude Code, 报告
keywords: MCP, API Token, Token, Skill, Claude Code, Codex, WorkBuddy, AI 报告, 交叉分析, 原始答卷, 导出链接, 自动生成
updated: 2026-12-14
---

# MCP 与 Skill 使用指南

surveyStar 提供独立的 **MCP 服务**（Model Context Protocol，Streamable HTTP），让 Claude Code、Codex、WorkBuddy 等 AI 客户端可以直接操作问卷平台：创建/修改/发布问卷、考试和网页，查看统计与交叉分析，分页读取原始答卷，主观题阅卷，导出 Excel/CSV，并基于数据生成 AI 分析报告。

配套的 **Skill** 是一份操作手册（Markdown 文件），安装后 AI 对问卷流程和规范的把握更稳定；不安装 Skill 也能正常使用 MCP。

## 一、生成 API Token

1. 登录平台，点击顶部导航「API Token」（也可以在右上角头像菜单或「个人中心」中进入）。
2. 点击「新建 Token」，填写名称（如 `Claude Code`）和有效期（1–365 天，默认 90 天）。
3. 生成后**完整 Token 只显示一次**（格式 `svt_...`），请立即复制保存；平台只保存哈希，之后无法再次查看。
4. 每个账号最多保留 10 个有效 Token；不再使用时可随时吊销，吊销后立即失效。

> Token 等价于你的账号权限，请勿发给他人或提交到代码仓库。如怀疑泄露，请立即吊销并重新生成。

## 二、接入 Claude Code（首期支持）

确保 surveyStar 后端与 MCP 服务已启动（本地开发默认后端 `:8000`、MCP `:8200`，详见项目 `README.md` / `mcp/README.md`）。

在终端执行（把 `svt_xxx` 替换为你的 Token）：

```bash
claude mcp add --transport http surveystar-local http://127.0.0.1:8200/mcp \
  --header "Authorization: Bearer svt_xxx"
```

公网部署后使用 `https://<域名>/mcp`：

```bash
claude mcp add --transport http surveystar https://<域名>/mcp \
  --header "Authorization: Bearer svt_xxx"
```

验证：

```bash
claude mcp list
```

显示已连接后，在对话中直接说：

- “用 surveyStar 列出我的问卷”
- “帮我做一份员工满意度问卷，先不要发布”
- “出一套 10 题、满分 100、60 分及格的测验草稿”
- “给这份问卷做交叉分析：部门和满意度有什么关系”
- “给这份问卷生成一份 AI 分析报告，先给我看，不要发布”
- “把这份问卷的答卷导出成 Excel”

### 安装 Skill（可选，推荐）

将项目中的 `skills/surveystar` 目录复制到 Claude Code 的 skills 目录：

```bash
# Git Bash
mkdir -p ~/.claude/skills
cp -r skills/surveystar ~/.claude/skills/
```

```powershell
# PowerShell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force ".\skills\surveystar" "$HOME\.claude\skills\"
```

重启/新开会话后，直接描述需求即可自动触发。

### Codex / WorkBuddy（后续实测）

- Codex：在 `~/.codex/config.toml` 配置远程 MCP（字段以实际版本为准）：

  ```toml
  [mcp_servers.surveystar]
  url = "https://<域名>/mcp"
  bearer_token_env_var = "SURVEYSTAR_TOKEN"
  ```

- WorkBuddy：在 MCP 设置中添加自定义 HTTP/Streamable HTTP 服务，URL 填 `https://<域名>/mcp`（本地联调 `http://127.0.0.1:8200/mcp`），自定义请求头 `Authorization: Bearer svt_xxx`。

## 三、MCP 能做什么（23 个工具）

| 分类 | 能力 |
| --- | --- |
| 通用 | 查看当前用户、列出/查看问卷、发布、关闭、重新发布、复制、查看 AI 点数、读取指南 |
| 普通问卷/考试 | 创建草稿（题目支持 JSON 数组或 JSONL）、修改标题/说明/设置、编辑题目（全量保存，已有答卷时只能隐藏不能删除/改题型） |
| 网页 | 创建网页草稿、读取 HTML、保存 HTML（≤1MB，自动静态检查并提示 warnings） |
| 数据与阅卷 | 频次统计、交叉分析、分页原始答卷（含逐题答案）、分页文本答案、单份答卷详情、主观题阅卷（自动重算）、导出 Excel/CSV 的 5 分钟下载链接 |
| AI 报告 | 一次获取报告数据集（频次统计 + 交叉表 + 等距抽样文本 + 口径说明） |

> 提示：`get_guide` 是按需参考工具，不是前置必调步骤；常见题目、网页和报告直接按工具说明与 Skill 内置规范生成即可。

**平台规则**：

- 不提供删除问卷/答卷的工具，需要删除请到网页端操作；
- 发布、关闭、重新发布前，AI 会先让你明确确认；
- 已有答卷后，题目只能隐藏不能删除，不能修改题型，已被作答的选项不能删除；
- 修改考试分值/正确答案/及格线后，后端会自动重算历史成绩；
- 不提供匿名答题/批量提交答卷工具。

## 四、AI 分析报告

AI 报告由 AI 客户端根据 MCP 返回的数据生成（平台服务端不调用大模型）：

1. AI 按内置报告规范与工具说明直接取数生成（报告固定 7 节结构；需要完整模板时可按需调用 `get_guide(topic="report")`）；
2. 通过 `get_report_data` 一次获取：频次统计、交叉分析（可选）、各文本题的等距抽样文本、统计口径与局限性说明；
3. 按固定 7 节结构输出 Markdown 报告：执行摘要、样本与方法、关键指标、分题洞察（频次分析）、交叉分析、开放题主题、结论与建议；
4. 报告中会写明样本量、文本抽样情况、多选题百分比口径、交叉分析口径（同时作答两题的答卷）、未设及格线时不谈及及格率等；
5. 报告可保存为本地 Markdown，或经你确认后发布为网页类型（报告页）。

> 原始答卷、文本答案与考试基础信息（如姓名、学号）可能包含个人信息：公开报告或网页前请确认已脱敏。

## 五、网页生成约定（MCP 与网页端通用）

AI 生成网页时遵循以下约定，网页编辑器中手工编写时也建议遵守：

- **外部资源**：JS/CSS 优先使用阿里云 CDN `https://g.alicdn.com/...` 并写死具体版本号（如 ECharts `5.6.0`）；禁止 `http://`、`@latest`/无版本路径、未知 CDN；其他 CDN 需确认；
- **安全红线**：禁止钓鱼、伪造平台登录界面、窃取凭据、挖矿/混淆脚本、恶意跳转、自动弹窗/强制下载、收集访问者输入发往第三方；
- **沙箱限制**：网页在无 same-origin 的沙箱 iframe 中运行，不能依赖 Cookie、localStorage/sessionStorage、`window.parent`，不能向平台提交表单；
- **内容**：单文件完整 HTML（≤1MB），有移动端 viewport，移动端优先；仅做展示与跳转，收集数据请使用普通问卷或考试；
- **发布前**：先在预览中确认效果。

MCP 创建/保存网页时会返回 `warnings`（如 `http://` 资源、非阿里云 CDN、`localStorage`、表单、可疑代码模式等），仅作提示，请修正或确认后再发布。详见[制作展示型网页](webpage-guide.md)。

## 六、常见问题

**Q：AI 提示「Token 无效或已过期」？**
A：到顶部导航「API Token」确认 Token 是否已过期或被吊销，重新生成后更新 MCP 客户端配置的 `Authorization` 请求头，并重启/重连客户端。

**Q：MCP 客户端连不上？**
A：确认后端（默认 `:8000`）和 MCP 服务（默认 `:8200`）已启动，可访问 `http://127.0.0.1:8200/health` 检查；确认 URL 以 `/mcp` 结尾；公网部署需在 `MCP_ALLOWED_HOSTS` 中加入域名，否则会返回 421；本地联调请使用 `127.0.0.1` 而非局域网 IP。

**Q：AI 怎么知道题目 JSON 怎么写？**
A：`create_survey` / `save_design` 的工具参数说明中已内置全部普通问卷/考试题型的字段速查与示例，且 Skill 的 `SKILL.md` 也包含题型速查，常见题目可直接生成，不需要先调用 `get_guide`。遇到复杂题型、不确定字段或校验失败时，AI 才会按需调用 `get_guide(topic="question-types")`（普通问卷）或 `topic="exam"`（考试）查阅详版，错误提示中也会给出该引导。

**Q：为什么 AI 不能删除问卷或题目？**
A：为避免误操作，MCP 不提供删除工具；问卷已有答卷后题目只能隐藏（`is_hidden`），不能删除或改题型。需要删除无答卷的问卷请到网页端「我的问卷」操作。

**Q：导出链接多久有效？**
A：MCP 生成的导出下载链接 5 分钟后失效，只读且绑定当前用户与问卷；过期后重新让 AI 生成即可。

更多统计口径见[数据统计、答卷与导出](stats-export.md)，考试规则见[考试功能指南](exam-guide.md)。
