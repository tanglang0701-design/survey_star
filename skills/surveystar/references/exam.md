# 考试功能指南

考试（`type="exam"`）支持自动判分 + 主观题人工阅卷，可选及格线、限时、题目/选项乱序和结果页展示控制。

## 1. 题型

### 计分题型（自动判分 / 人工阅卷）

| 题型 | type | 判分方式 | 关键字段 |
|---|---|---|---|
| 单选题 | `single_choice` | 自动 | `score`、`options`、正确答案 |
| 多选题 | `multi_choice` | 自动（全对得满分，否则 0 分） | `score`、`options`、正确答案集合 |
| 判断题 | `true_false` | 自动 | `score`、正确答案（true/false） |
| 填空题 | `fill_blank` | 自动，按空给分 | `blanks`（每空标准答案、匹配规则、分值）、`score` |
| 主观简答题 | `essay` | 人工阅卷 | `score`（满分）、`analysis`（评分参考，可选） |

### 基础信息题（不计分）

| 题型 | type | 说明 |
|---|---|---|
| 单行文本 | `text_input` | 姓名、学号、手机号等；可设 `max_length`、`placeholder` |
| 下拉选择 | `dropdown` | 所属部门、年级等；需要 `options` |
| 多行文本 | `textarea` | 备注、说明；可设 `max_length` |

基础信息题**不设置 `score`、`answer`、`correct_answer`、`analysis`**（后端强制置 0/空），不计入总分与判分；支持必答与隐藏。

## 2. 考试设置（`settings`）

创建时通过 `create_survey(settings={...})` 或后续 `update_survey(settings={...})` 设置：

| 字段 | 默认 | 说明 |
|---|---|---|
| `duration_minutes` | 0 | 限时（分钟），0–600；0 表示不限时 |
| `pass_score` | 0 | 及格线；0 表示不设及格线（不判定是否及格）；可设为任意非负数 |
| `shuffle_questions` | false | 按考生随机题目顺序 |
| `shuffle_options` | false | 按考生随机选项顺序 |
| `show_score` | true | 结果页是否向考生展示得分 |
| `show_answer` | true | 结果页是否向考生展示正确答案与解析 |

**注意**：修改 `pass_score` 会触发已有考试答卷重算是否及格；修改题目分值/正确答案也会重算历史成绩。操作前提醒用户。

## 3. 正确答案写法

### 3.1 选择题 / 判断题（推荐简化写法 `answer`）

```json
{"type": "single_choice", "title": "公司成立于哪一年？", "required": true, "score": 10,
 "options": ["2008", "2010", "2012", "2015"], "answer": "2010",
 "analysis": "公司成立于 2010 年。"}
```

- 单选题 `answer`：正确选项的**文案字符串**（`label`）；
- 多选题 `answer`：正确选项文案数组，例如 `["读书", "音乐"]`；
- 判断题 `answer`：`true` / `false` 或 `"正确"` / `"错误"`；
- 也可以直接在选项对象上标记 `"correct": true`（单选只能一个，多选至少一个）：
  `"options": [{"label": "A"}, {"label": "B", "correct": true}]`；
- 若选项文案重复或需要精确控制，使用完整写法 `correct_answer`（传选项 ID 或完整结构）：
  - 单选/判断/下拉：`{"answer": "o_xxxx"}`；
  - 多选：`{"answer": ["o_xxxx", "o_yyyy"]}`。
  `answer` 与 `correct_answer` 不要同时传（优先传 `correct_answer`）。

### 3.2 填空题（标准答案在 `blanks` 中）

```json
{
  "type": "fill_blank",
  "title": "请填写公司全称与总部所在城市。",
  "required": true,
  "blanks": [
    {"answer": "示例科技有限公司", "match": "exact", "ignore_case": false, "score": 10},
    {"answer": "北京", "match": "contains", "ignore_case": false, "score": 10}
  ]
}
```

- `blanks` 每项：`answer`（标准答案，必填）、`score`（该空分值）、`match`（`exact` 精确匹配 / `contains` 包含匹配，默认 exact）、`ignore_case`（忽略大小写，默认 false）、`placeholder`（可选）；
- 各空 `score` 之和必须等于题目 `score`；如果省略题目 `score`，MCP 会自动设为各空分值之和；
- 学生答案按空存储为 `{blank_id: 文本}`，按空分别判分；
- 考试填空题不使用 `correct_answer`。

### 3.3 简答题（`essay`）

```json
{"type": "essay", "title": "请简述你对本岗位的理解。", "score": 20,
 "analysis": "评分参考：结合岗位职责、个人优势与学习计划展开。"}
```

- `score` 为满分值（必须 > 0）；`analysis` 可作为评分参考/解析（可选）；
- 交卷后不自动出分，答卷状态进入「待阅卷」（grading），由创建者用 `grade_response` 逐题打分与填写评语；全部主观题阅卷完成后自动变为「已阅卷」（graded）并生成最终总分、是否及格。

## 4. 完整考试示例

```json
{
  "type": "exam",
  "title": "新员工入职培训测验",
  "description": "满分 100 分，60 分及格，限时 30 分钟。",
  "settings": {
    "duration_minutes": 30,
    "pass_score": 60,
    "shuffle_questions": false,
    "shuffle_options": true,
    "show_score": true,
    "show_answer": true
  },
  "questions": [
    {
      "type": "single_choice",
      "title": "公司成立于哪一年？",
      "required": true,
      "score": 10,
      "options": ["2008", "2010", "2012", "2015"],
      "answer": "2010",
      "analysis": "公司成立于 2010 年。"
    },
    {
      "type": "multi_choice",
      "title": "以下哪些是公司的核心价值观？",
      "required": true,
      "score": 10,
      "options": ["客户第一", "拥抱变化", "团队合作", "各自为战"],
      "answer": ["客户第一", "拥抱变化", "团队合作"],
      "analysis": "核心价值观为客户第一、拥抱变化、团队合作。"
    },
    {
      "type": "true_false",
      "title": "年假需要提前申请。",
      "required": true,
      "score": 10,
      "answer": true
    },
    {
      "type": "fill_blank",
      "title": "请填写公司全称与总部所在城市。",
      "required": true,
      "blanks": [
        {"answer": "示例科技有限公司", "match": "exact", "ignore_case": false, "score": 10},
        {"answer": "北京", "match": "contains", "ignore_case": false, "score": 10}
      ]
    },
    {
      "type": "essay",
      "title": "请简述你对本岗位的理解。",
      "score": 30,
      "analysis": "评分参考：结合岗位职责、个人优势与学习计划展开。"
    },
    {"type": "text_input", "title": "姓名", "required": true},
    {"type": "dropdown", "title": "所属部门", "required": true, "options": ["研发", "产品", "运营"]}
  ]
}
```

## 5. 统计、阅卷与导出

- **统计** `get_stats`：概览含平均分、最高/最低分、及格率（仅设置及格线 `pass_score > 0` 时存在）、分数分布、待阅卷数；各题含正确率/得分；文本题含答案列表（最近 ≤200 条）。
- **待阅卷列表**：`list_responses(survey_id, status="grading")` 返回状态为待阅卷的答卷；
- **查看答卷**：`get_response(survey_id, response_id)` 返回题目、学生答案、正确答案、解析与得分信息；
- **阅卷**：`grade_response(survey_id, response_id, grades=[{"question_id": 主观题ID, "score": 4, "comment": "不错"}])`；只能对 `essay` 题打分，分数 0 到满分之间；提交后后端自动重算客观题得分、主观题得分、总分、是否及格与状态；
- **原始答卷分页**：`list_responses(..., include_answers=true)`（返回逐题 `value` 与可读 `display`，考试含各题得分与总分）；
- **文本答案分页**：`list_text_answers(survey_id, question_id)`（主观题/文本题按提交时间分页，含 `score`/`comment`）；
- **导出**：`export_responses(survey_id, format="xlsx"|"csv")` 返回 5 分钟有效链接。

## 6. 编辑规则与注意事项

- 出题前先读本指南；创建后把题目、答案、分值与设置复述给用户确认；
- 发布前后端校验：计分题 `score > 0` 且正确答案有效；填空题每空有标准答案且各空分值之和等于题目分值；至少一道可作答题目；
- 已有答卷后：题目只能隐藏、不能删除、不能改题型；已被作答的选项不能删除；可新增题目；
- 修改题目分值/答案/及格线会自动重算历史成绩（`save_design` / `update_survey` 触发），操作前提醒用户；
- 不设及格线（`pass_score=0`）时不会判定是否及格，统计/报告不展示及格率。
