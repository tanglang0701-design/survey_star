---
name: surveystar
description: 使用 surveyStar 问卷平台创建、发布、管理问卷、考试和网页，查看统计、答卷、阅卷和导出数据，并基于问卷数据生成 AI 分析报告。当用户需要做调查、收集反馈、出题考试、制作落地页/介绍页，或分析问卷数据、生成报告时使用。
---

# surveyStar 问卷平台

通过 surveyStar MCP 工具操作问卷平台。平台支持三种内容类型：**普通问卷（normal）**、**考试（exam）**、**网页（webpage，展示型 HTML 页面）**，以及频次分析、交叉分析、原始答卷查询、导出和 AI 分析报告。

## 何时使用

出现以下需求时使用本 Skill：

- 做问卷、调查、满意度、反馈、报名、投票、信息收集；
- 出题、考试、测验、批改、主观题阅卷；
- 制作活动页、落地页、产品介绍页、通知公告；
- 查看问卷统计、频次分析、交叉分析、答卷明细、导出 Excel/CSV；
- 基于问卷数据生成 AI 分析报告。

## 前置条件

- 已配置 surveyStar MCP（URL + 请求头 `Authorization: Bearer svt_xxx`）；
- Token 获取：平台网页端登录 → 个人中心 → API Token → 新建（明文只显示一次）；
- 遇到 401：引导用户到「个人中心 → API Token」重新生成或更换 Token；
- 平台流程与核心规则已写在本 Skill 中；需要更完整的参数说明/错误处理/模板时，按需调用 `get_guide(topic="usage")` 或阅读 `references/usage.md`（可选，不是前置步骤）。

## 可用工具速查（23 个）

**通用**

- `get_me`：当前 Token 对应的用户信息；
- `list_surveys`：分页列出问卷/考试/网页（支持关键词、类型、状态筛选）；
- `get_survey`：获取完整详情与题目（含题目/选项 ID、是否已有答卷、`public_url`）；
- `publish_survey`：发布，返回 `public_url`（发布前必须用户确认）；
- `close_survey`：关闭（需确认）；`reopen_survey`：重新发布（需确认）；
- `duplicate_survey`：复制为草稿；
- `get_ai_points`：查看 AI 点数余额与流水；
- `get_guide`：读取指南（`usage` / `question-types` / `exam` / `webpage` / `report`）。

**普通问卷与考试**

- `create_survey`：创建普通问卷/考试草稿并写入题目（`questions` JSON 数组或 `questions_jsonl` 二选一）；
- `update_survey`：修改标题、说明、设置；
- `save_design`：全量替换题目结构（编辑题目用；已有答卷时只能隐藏不能删除）。

**网页**

- `create_webpage`：创建网页草稿（可同时保存 HTML，返回警告）；
- `get_webpage_html`：读取 HTML；
- `save_webpage_html`：保存 HTML（≤1MB，返回警告）。

**数据与分析**

- `get_stats`：频次分析（各题票数/占比/分布/NPS/正确率；考试含平均分、及格率、分数分布、待阅卷数）；
- `list_responses`：分页答卷；`include_answers=true` 返回逐题答案（原始答卷分页）；
- `get_response`：单份答卷详情（答案、得分、正确答案、解析、评语）；
- `grade_response`：主观简答题（`essay`）阅卷打分与评语，后端自动重算；
- `export_responses`：生成 5 分钟有效的 Excel/CSV 下载链接；
- `cross_tabulate`：两道选择题交叉分析；
- `list_text_answers`：分页读取某道文本题的答案；
- `get_report_data`：一次获取报告数据集（统计 + 交叉表 + 抽样文本 + 口径说明）。

**平台不提供删除工具**：用户需要删除问卷/答卷时，引导到网页端操作。

## 题型格式速查（常见题型直接按此生成，无需先调用 get_guide）

题目通过 `questions`（对象数组）或 `questions_jsonl`（每行一个对象，忽略空行与 `#` 注释）传入，二选一。
通用字段：`type`、`title`、`description`、`required`、`is_hidden`、`id`（仅编辑已有题目时传）、`score`（考试计分题）、`answer` / `correct_answer`（考试答案）、`analysis`（考试解析）。选项/行列可写字符串数组，或 `{id?, label, is_hidden?}` 对象数组。

**普通问卷 15 种题型**

| 题型 | 关键字段 |
|---|---|
| `single_choice` / `multi_choice` / `dropdown` / `ranking` | `options`（至少 2 个可见，排序题 ≥1） |
| `fill_blank`（普通） | `max_length`（默认 500）、`placeholder` |
| `textarea` | `max_length`（默认 2000）、`placeholder` |
| `nps` | `min_label`、`max_label` |
| `datetime` | `mode`（date / time / datetime）、`min`、`max` |
| `matrix_fill` | `rows`、`columns` |
| `matrix_single` / `matrix_multi` | `rows`、`options` |
| `table_fill` | `rows`、`columns` |
| `table_dropdown` | `rows`、`columns`（每列 `{"label": "...", "options": [...]}`） |
| `page_break` | 无字段 |
| `paragraph` | `description` 放说明内容 |

**考试 8 种题型**

| 题型 | 关键字段 |
|---|---|
| `single_choice` / `multi_choice` / `dropdown`（计分） | `score`、`options`、正确答案 |
| `true_false`（计分） | `score`、`answer: true/false`（或 `"正确"`/`"错误"`） |
| `fill_blank`（计分） | `blanks: [{"answer": "...", "match": "exact\|contains", "ignore_case": false, "score": 5}]`；各空 `score` 之和等于题目 `score`（未传 `score` 自动取和）；不使用 `correct_answer` |
| `essay`（人工阅卷） | `score` 满分、`analysis` 评分参考（可选） |
| `text_input` / `textarea`（基础信息，不计分） | `max_length`、`placeholder`；**不设 `score`/`answer`/`analysis`** |
| `dropdown`（基础信息，不计分） | `options`；**不设 `score`/`answer`/`analysis`** |

**考试选择题答案**：简化写法 `answer` 填正确选项文本（单选 `"2010"`，多选 `["A","C"]`），或在选项对象上标 `"correct": true`；需要精确控制或选项文本重复时用 `correct_answer: {"answer": "选项ID"}`（多选传 ID 数组）。`answer` 与 `correct_answer` 不要同时传。

```json
{"type":"single_choice","title":"部门","required":true,"options":["研发","产品","运营"]}
{"type":"single_choice","title":"1+1=?","score":10,"options":["1","2","3"],"answer":"2","analysis":"基础算术"}
```

> 上面覆盖了常见写法。遇到复杂题型（矩阵、表格下拉、考试多空填空等）、不确定字段或校验失败时，再调用 `get_guide(topic="question-types")`（普通问卷）或 `topic="exam"`（考试），或阅读 `references/` 对应文件的详版说明与更多示例。

## 普通问卷标准流程

1. **确认需求**：目的、题型、题目、选项、必答项、提交提示文案；
2. **直接生成题目**：按上方「题型格式速查」生成（复杂题型、不确定字段或校验失败时再调用 `get_guide(topic="question-types")` 或阅读 `references/question-types.md`）；
3. **创建草稿**：调用 `create_survey`（`type="normal"`，工具说明中也含题型速查与示例）；
4. **复述确认**：把题目、选项与设置复述给用户确认；
5. **发布**：用户明确确认后调用 `publish_survey`，把返回的 `public_url` 给用户；
6. **修改**：
   - 改标题/说明/设置：`update_survey`；
   - 改题目：先 `get_survey` 获取题目与选项 ID → 修改后调用 `save_design` 全量回传（保留项原样带 `id`，新增项不传 `id`）；
   - 已有答卷后只能设 `is_hidden: true` 隐藏题目/选项，不能删除题目、不能改题型、不能删除已被作答的选项。

示例（题目数组）：

```json
{
  "type": "normal",
  "title": "员工满意度调查",
  "description": "匿名填写，约 3 分钟",
  "questions": [
    {"type": "single_choice", "title": "你所在的部门", "required": true, "options": ["研发", "产品", "运营", "其他"]},
    {"type": "nps", "title": "你向朋友推荐我们公司的可能性有多大？"},
    {"type": "textarea", "title": "还有什么建议？", "max_length": 500}
  ]
}
```

## 考试标准流程

1. **确认设计**：题量、题型、每题分值、总分、及格线（0 表示不设）、限时分钟数、是否乱序、结果页展示得分/答案；
2. **直接生成题目**：按上方「题型格式速查」生成（复杂规则/不确定字段/校验失败时再调用 `get_guide(topic="exam")` 或阅读 `references/exam.md`）；
3. **创建草稿**：`create_survey`（`type="exam"`）；计分题必须设置 `score` 与正确答案，解析写在 `analysis`；填空题 `blanks` 各空分值之和等于题目分值；基础信息题（`text_input` / `dropdown` / `textarea`）不设分值与答案；
4. **复述确认** → 用户确认后 `publish_survey`；
5. **统计**：`get_stats` 查看平均分、及格率、分数分布、各题正确率、待阅卷数；
6. **阅卷**：`list_responses(status="grading")` → `get_response` 查看主观题答案与满分 → `grade_response` 打分与评语（仅 `essay` 题，后端自动重算总分与是否及格）；
7. **修改**：改分值/答案/及格线会重算历史成绩，操作前提醒用户；
8. **导出**：`export_responses` 返回 5 分钟有效的 xlsx/csv 下载链接。

## 网页标准流程

1. **确认用途**：风格、内容、是否需要图表；
2. **生成 HTML**：单个完整 HTML（≤1MB，含 viewport，移动端友好）；JS/CSS 优先阿里云 CDN `https://g.alicdn.com/...` 且固定版本号，禁止 `http://`、`@latest`、未知 CDN；严禁恶意/钓鱼/挖矿/混淆代码；沙箱无 same-origin，不能依赖 cookie/localStorage/window.parent；链接使用完整 https URL。可直接使用 `references/templates/` 模板；需要完整规范或 ECharts 示例时再调用 `get_guide(topic="webpage")` 或阅读 `references/webpage.md`；
3. **创建草稿**：`create_webpage`；若返回 `warnings`，先修正或向用户解释后再继续；
4. **确认发布**：把页面内容和效果说明给用户，用户确认后 `publish_survey` 返回 `public_url`；
5. **修改**：先 `get_webpage_html` 读取原文，再 `save_webpage_html` 保存修改。

## 数据分析流程

1. `get_survey` 查看样本量、题目与题目 ID；
2. `get_stats` 看各题频次分布（票数、占比、NPS、考试正确率与分数分布）；
3. 需要分组差异时用 `cross_tabulate(row_question_id, col_question_id)`（支持单选/多选/下拉/判断；说明 `base` 为同时作答两题的答卷数）；
4. 需要原文时用 `list_text_answers` 分页读取某道文本题，或用 `list_responses(include_answers=true)` 分页读取原始答卷逐题答案；
5. 输出 Markdown 分析时必须写明：样本量、多选题占比可能超过 100%、交叉分析口径、未设及格线时不谈及及格率、主观题/待阅卷情况、局限性。

## AI 报告标准流程

1. **确认范围**：哪份问卷、分析目的、关注题目、需要哪些交叉分析、输出形式（本地 Markdown 或发布为网页）；
2. **取数**：
   - `get_survey` 拿题目与题目 ID；
   - 选定交叉分析题目对（选择题）；
   - `get_report_data(survey_id, max_text_per_question=50, cross_tabs="行题ID:列题ID,...")` 一次获取频次统计 + 交叉表 + 抽样文本 + 口径说明；
   - 需要补充时再用 `get_stats`、`cross_tabulate`、`list_text_answers`、`list_responses`（不要逐页拉全量原始答卷）；
3. **生成报告（固定 7 节 Markdown）**：
   1. 执行摘要
   2. 样本与方法
   3. 关键指标
   4. 分题洞察（频次分析）
   5. 交叉分析
   6. 开放题主题
   7. 结论与建议
4. **必须披露**：样本量、数据时间范围/生成时间、文本是否为抽样及抽样数量、多选题百分比口径、交叉分析口径、未设及格线时不谈及及格率、待阅卷提示、局限性；引用原文前去除个人信息；
5. **输出**：直接输出 Markdown 供用户保存；或用户确认后按网页规范生成报告页（可参考 `references/templates/report-page.html`），`create_webpage` → `publish_survey`（发布前必须让用户确认）。需要完整报告规范/模板时可再调用 `get_guide(topic="report")` 或阅读 `references/report.md`（可选）。

## 约束

- 发布、关闭、重新发布前必须让用户明确确认；把 `public_url` 告知用户；
- 不提供删除工具，不绕过平台编辑限制；
- 只操作当前用户自己的内容；遇到 404/403 如实告知，不要猜测；
- 原始答卷、文本答案、报告数据可能包含个人信息（含考试基础信息题姓名/学号等）：不要外传，不要写入公开网页；报告公开前脱敏并让用户确认；
- 网页 HTML 规范：阿里云 CDN 固定版本、禁止 `http://`/`@latest`/未知 CDN、禁止恶意攻击/钓鱼/伪造登录界面/挖矿/混淆脚本/自动弹窗跳转/收集用户输入发往第三方、沙箱限制、≤1MB；
- 编辑已有答卷的问卷时只能隐藏题目/选项；修改前先 `get_survey` 拿 ID，再 `save_design`；
- 修改考试分值/答案/及格线会重算历史成绩，操作前提醒用户；
- 不要把大段 HTML 或全量答卷整段复述给用户，只说明改动与要点。

## 示例对话

- **满意度问卷**：“帮我做一份 10 题左右的员工满意度问卷，匿名。” → 读 `question-types` → 生成题目并确认 → `create_survey` → 确认后 `publish_survey` → 返回链接。
- **创建考试**：“出一套 10 题、满分 100、60 分及格、30 分钟的测验草稿。” → 读 `exam` → 生成分值/答案/解析 → `create_survey(type="exam")` → 复述确认。
- **阅卷**：“给刚才那份考试的简答题打分。” → `list_responses(status="grading")` → `get_response` → `grade_response`。
- **导出数据**：“把这份问卷的答卷导出成 Excel。” → `export_responses(format="xlsx")` → 把 `download_url` 给用户。
- **交叉分析**：“看看不同部门对食堂满意度有没有差异。” → `get_survey` 找两道题 ID → `cross_tabulate` → 解读 `row_percent`/`col_percent` 并说明 `base`。
- **产品介绍页**：“做一个产品介绍页，带一张销量柱状图。” → 读 `webpage` → 生成单文件 HTML → `create_webpage` → 用户确认 → `publish_survey`。
- **AI 报告**：“给这份问卷生成一份分析报告，先给我看，不要发布。” → 读 `report` → `get_report_data` → 按 7 节输出 Markdown（不发布）。

## 参考文件

- `references/usage.md`：平台操作手册与全部工具参数说明；
- `references/question-types.md`：普通问卷 15 种题型字段与示例；
- `references/exam.md`：考试题型、判分、阅卷与设置；
- `references/webpage.md`：网页生成规范与安全检查清单；
- `references/report.md`：AI 报告结构、口径与模板；
- `references/templates/`：可直接改写的单文件 HTML 模板（`landing.html`、`report-page.html`）。
