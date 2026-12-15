# surveyStar 平台操作手册

本手册是 surveyStar MCP 的详版操作说明，需要更完整的参数说明、流程与错误处理时查阅。常见题型与核心规则已内置在 `create_survey` / `save_design` 工具描述与 `SKILL.md` 中；题目格式详版见 `question-types.md` / `exam.md`，网页规范见 `webpage.md`，AI 报告规范见 `report.md`。

## 1. 平台概览

surveyStar 支持三类内容：

| 类型 | type | 适用 | 说明 |
|---|---|---|---|
| 普通问卷 | `normal` | 调查、反馈、投票、报名 | 15 种题型/组件，匿名填写，有统计与导出 |
| 考试 | `exam` | 测验、作业、考核 | 计分题型自动判分 + 主观题人工阅卷；可选及格线、限时、乱序、基础信息题 |
| 网页 | `webpage` | 介绍页、活动页、报告页 | 保存整份 HTML（≤1MB），沙箱 iframe 展示，无答卷 |

所有数据属于当前 API Token 对应的用户；平台会做归属校验。**不提供删除工具**，需要删除时引导用户到网页端。

## 2. 认证与常见错误

- MCP 请求头：`Authorization: Bearer svt_xxx`（个人中心 → API Token 生成，明文只显示一次）。
- 工具不接收 Token 参数，MCP 自动透传。
- 错误处理：

| 情况 | 含义 | 处理 |
|---|---|---|
| 401 | Token 无效、过期或已吊销 | 引导用户到 个人中心 → API Token 重新生成/更换 |
| 403 | 无权访问该资源/账号停用 | 如实告知，不要猜测或绕过 |
| 404 | 内容不存在或不属于当前用户 | 检查 ID 是否正确 |
| 400 | 业务校验失败 | 按返回的中文提示修正参数/题目后重试 |
| 409 | 冲突（如 Token 数量上限） | 如实告知 |
| 422 | 参数格式错误 | 按提示修正参数 |
| 5xx / 超时 | 平台暂时不可用 | 提示稍后重试，最多重试一次 |

## 3. 工具速查（23 个）

### 通用

| 工具 | 关键参数 | 说明 |
|---|---|---|
| `get_me` | 无 | 当前用户信息，可用于验证 Token |
| `list_surveys` | `page=1, page_size=20, keyword?, type?, status?` | 分页列表；`type`: normal/exam/webpage；`status`: draft/published/closed；已发布条目含 `public_url` |
| `get_survey` | `survey_id` | 完整详情与题目（含题目/选项 ID、`has_responses`、`used_ids`、`public_url`）；网页不含 HTML |
| `publish_survey` | `survey_id` | 发布并返回 `public_url`；发布前必须用户确认 |
| `close_survey` | `survey_id` | 关闭已发布内容；需用户确认 |
| `reopen_survey` | `survey_id` | 重新发布已关闭内容；需用户确认 |
| `duplicate_survey` | `survey_id` | 复制为草稿（选项/行列 ID 重新生成；网页同步复制 HTML） |
| `get_ai_points` | `page=1, page_size=10` | AI 点数余额与流水 |
| `get_guide` | `topic` | 读取指南：`usage` / `question-types` / `exam` / `webpage` / `report` |

### 普通问卷与考试

| 工具 | 关键参数 | 说明 |
|---|---|---|
| `create_survey` | `type: normal\|exam`, `title`, `description?`, `settings?`, `questions?` 或 `questions_jsonl?` | 创建草稿并写入题目；题目格式先读对应指南；不会自动发布 |
| `update_survey` | `survey_id`, `title?`, `description?`, `settings?` | 修改基本信息/设置；不改题目；考试设置变更可能重算历史成绩 |
| `save_design` | `survey_id`, `questions?` 或 `questions_jsonl?` | **全量替换**题目；先 `get_survey` 取 ID，保留项原样带回 `id`；已有答卷时只能隐藏不能删除/改题型/删已作答选项 |

### 网页

| 工具 | 关键参数 | 说明 |
|---|---|---|
| `create_webpage` | `title`, `html?`, `description?` | 创建网页草稿；返回 `page` 与 `warnings` |
| `get_webpage_html` | `survey_id` | 读取 HTML 及字符数/字节数/1MB 上限 |
| `save_webpage_html` | `survey_id`, `html` | 保存 HTML（≤1MB）；返回 `warnings` |

### 数据、阅卷与导出

| 工具 | 关键参数 | 说明 |
|---|---|---|
| `get_stats` | `survey_id` | 频次分析：各题票数/占比/分布/NPS/正确率、文本列表（最近 ≤200 条）；考试含平均分/最高最低/及格率（仅设及格线时）/分数分布/待阅卷数 |
| `list_responses` | `survey_id, page=1, page_size=20, status?, include_answers=false, anonymize=true` | 默认返回摘要；`include_answers=true` 返回逐题答案（原始 `value` + 可读 `display`，默认不返回答卷 ID）；`page_size` 最大 100 |
| `get_response` | `survey_id, response_id` | 单份答卷详情：逐题答案、得分、正确答案、解析、评语 |
| `grade_response` | `survey_id, response_id, grades` | 主观简答题阅卷：`grades=[{"question_id":3,"score":4,"comment":"不错"}]`；仅 `essay` 题；后端自动重算总分/及格/状态 |
| `export_responses` | `survey_id, format="xlsx"` | 生成 5 分钟有效的下载链接，返回 `download_url`；`format` 为 xlsx 或 csv |
| `cross_tabulate` | `survey_id, row_question_id, col_question_id` | 两题交叉分析，支持单选/多选/下拉/判断；返回 `base`、行列计数、`row_percent`、`col_percent`、`notes` |
| `list_text_answers` | `survey_id, question_id, page=1, page_size=50, status?` | 分页读取文本题答案（填空/多行文本/单行文本/简答/日期），按提交时间倒序；`page_size` 最大 200 |
| `get_report_data` | `survey_id, max_text_per_question=50, cross_tabs?` | 报告数据集：`stats` + `cross_tabs` + 抽样 `text_samples` + `meta.notes`；`cross_tabs` 格式 `"行题ID:列题ID,..."`，最多 10 对 |

## 4. 通用流程与约束

### 4.1 创建与修改

1. 创建/修改前先向用户确认标题、类型、题目、选项与关键设置；
2. 发布、关闭、重新发布前必须让用户明确确认；发布后把 `public_url` 告知用户；
3. 问卷/考试/网页都可以编辑：
   - 改标题/说明/设置：`update_survey`（网页同样适用）；
   - 改普通问卷/考试题目：`get_survey` → 修改 → `save_design`（全量回传）；
   - 改网页 HTML：`get_webpage_html` → 修改 → `save_webpage_html`。
4. **已有答卷后的编辑限制**（后端强制校验）：
   - 只能把题目/选项/行列设为 `is_hidden: true` 隐藏；不能删除题目；不能修改题型；
   - 已被作答的选项/行列不能删除；未被作答的可以删除；
   - 可以新增题目（只影响之后的新答卷）；
   - 可以改文案、必答属性、顺序、分值/答案/解析/及格线（考试修改会触发历史成绩重算，需提醒用户）。

### 4.2 题目输入格式

`create_survey` / `save_design` 支持两种格式二选一：

- `questions`：题目对象 JSON 数组；
- `questions_jsonl`：JSONL 文本，每行一个题目对象，空行和 `#` 注释行忽略。

示例：

```json
{"type":"single_choice","title":"你最喜欢的颜色","required":true,"options":["红","蓝","绿"]}
{"type":"textarea","title":"建议","max_length":500}
```

通用字段：`type`、`title`、`description`、`required`、`is_hidden`、`id`（仅编辑已有题目时）、`config`（高级用法，一般无需直接传）、`score`（考试计分题）、`answer`/`correct_answer`（考试答案）、`analysis`（考试解析）。

详细题型字段与示例见 `question-types.md` 与 `exam.md`。

### 4.3 发布校验（后端会拒绝并返回原因）

- 普通问卷：至少一道可作答题目；题干非空；选择题可见选项数量足够（排序题 ≥1，其他 ≥2）；矩阵/表格题有可见行/列/选项。
- 考试：额外要求计分题分值 > 0、正确答案有效；填空题每个空有标准答案且各空分值之和等于题目分值；基础信息题不计分。
- 网页：HTML 非空且 ≤ 1MB。

### 4.4 数据与隐私

- 答卷、文本答案、基础信息题（如姓名/学号）、报告数据可能包含个人信息：
  - 不要外传、不要未经确认写入公开网页；
  - 报告对外发布前脱敏并让用户确认；
  - `list_responses(include_answers=true)` 默认匿名（不返回答卷 ID）；
- 报告取数优先 `get_report_data`（自带抽样与口径说明），不要逐页拉取全量原始答卷；
- `export_responses` 返回的链接 5 分钟过期，把链接给用户下载即可，不要把文件内容塞进对话。

### 4.5 常见任务示例

- **做一份问卷**：读 `question-types` → 确认需求 → `create_survey` → 复述确认 → `publish_survey`。
- **修改问卷**：`get_survey` → 计算改动 → `save_design`（保留 ID）。
- **出一套考试**：读 `exam` → 确认设计 → `create_survey(type="exam")` → 确认后发布。
- **阅卷**：`list_responses(status="grading")` → `get_response` → `grade_response`。
- **统计与导出**：`get_stats` → `cross_tabulate` / `list_text_answers` / `list_responses` → `export_responses`。
- **生成 AI 报告**：读 `report` → `get_report_data` → 按 7 节输出；确认后可发布为网页。
- **做网页**：读 `webpage` → 生成完整 HTML → `create_webpage` → 用户确认 → `publish_survey`。
