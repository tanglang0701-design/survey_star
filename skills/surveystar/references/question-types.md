# 普通问卷题型与示例

普通问卷（`normal`）支持以下 15 种题型/组件。生成 `questions` 或 `questions_jsonl` 时使用这里的简化格式，MCP 会自动转换为平台后端结构。

## 1. 通用字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `type` | string | 题型标识，见下表 |
| `title` | string | 题干/标题（段落说明可为空） |
| `description` | string | 题目说明；段落说明组件在此放富文本/说明内容 |
| `required` | bool | 是否必答，默认 `false`（结构组件忽略） |
| `is_hidden` | bool | 是否隐藏，默认 `false` |
| `id` | int | 仅编辑已有题目时传后端题目 ID；新建不传 |
| `options`/`rows`/`columns` 等 | array | 见各题型说明；字符串或 `{id?, label, is_hidden?}` 对象 |

**编辑已有题目时**：先 `get_survey` 读取题目及选项/行列 ID；`save_design` 时保留项必须原样带回 `id` 与 `is_hidden`。隐藏用 `is_hidden: true`，不要删除（已有答卷时删除会被后端拒绝）。

## 2. 题型一览

| 题型 | type | 作用 | 关键字段 |
|---|---|---|---|
| 单选 | `single_choice` | 选项单选 | `options`（至少 2 个可见） |
| 多选 | `multi_choice` | 选项多选 | `options`（至少 2 个可见） |
| 下拉选择 | `dropdown` | 下拉选一项 | `options`（至少 2 个可见） |
| 填空 | `fill_blank` | 单行文本输入 | `max_length`（默认 500）、`placeholder` |
| 多行文本 | `textarea` | 多行文本输入 | `max_length`（默认 2000）、`placeholder` |
| 排序 | `ranking` | 拖拽排序 | `options`（至少 1 个可见） |
| NPS 量表 | `nps` | 0–10 打分 | `min_label`、`max_label` |
| 日期时间 | `datetime` | 日期/时间/日期时间 | `mode`（date/time/datetime）、`min`、`max` |
| 矩阵填空 | `matrix_fill` | 行×列交叉填写文本 | `rows`、`columns` |
| 矩阵单选 | `matrix_single` | 每行单选 | `rows`、`options` |
| 矩阵多选 | `matrix_multi` | 每行多选 | `rows`、`options` |
| 表格填空 | `table_fill` | 表头固定表格填文本 | `rows`、`columns` |
| 表格下拉 | `table_dropdown` | 每列是下拉选项的表格 | `rows`、`columns`（每列含 `options`） |
| 分页 | `page_break` | 将填写页分页 | 无 |
| 段落说明 | `paragraph` | 插入说明文字（不收集答案） | `description`（富文本/文本） |

## 3. 各题型示例

### 单选 / 多选 / 下拉 / 排序

```json
{"type": "single_choice", "title": "你所在的部门", "required": true, "options": ["研发", "产品", "运营", "其他"]}
```

```json
{"type": "multi_choice", "title": "你使用过哪些功能？", "options": ["统计图表", "导出 Excel", "在线考试", "网页展示"]}
```

```json
{"type": "dropdown", "title": "学历", "options": ["大专及以下", "本科", "硕士", "博士"]}
```

```json
{"type": "ranking", "title": "请按重要性排序", "options": ["价格", "品质", "服务", "品牌"]}
```

选项也可写成对象形式（编辑已有题目时使用，保留原 ID）：

```json
{"type": "single_choice", "title": "性别", "options": [
  {"id": "o_abc123", "label": "男", "is_hidden": false},
  {"id": "o_def456", "label": "女", "is_hidden": false}
]}
```

### 填空 / 多行文本

```json
{"type": "fill_blank", "title": "姓名", "required": true, "max_length": 20, "placeholder": "请输入姓名"}
```

```json
{"type": "textarea", "title": "还有什么建议？", "max_length": 500, "placeholder": "选填"}
```

### NPS / 日期时间

```json
{"type": "nps", "title": "你向朋友推荐我们的可能性有多大？", "min_label": "完全不推荐", "max_label": "非常推荐"}
```

```json
{"type": "datetime", "title": "预约日期", "mode": "date", "min": "2026-01-01", "max": "2026-12-31"}
```

`mode` 可选 `date`、`time`、`datetime`；`min`/`max` 可留空。

### 矩阵题

```json
{"type": "matrix_fill", "title": "请填写各区负责人",
 "rows": ["华东", "华北"], "columns": ["负责人", "联系电话"]}
```

```json
{"type": "matrix_single", "title": "请评价以下方面",
 "rows": ["响应速度", "专业程度"], "options": ["非常满意", "满意", "一般", "不满意"]}
```

```json
{"type": "matrix_multi", "title": "各场景下使用过的功能",
 "rows": ["日常办公", "项目管理"], "options": ["文档", "表格", "演示", "聊天"]}
```

### 表格题

```json
{"type": "table_fill", "title": "家庭成员信息",
 "rows": ["成员一", "成员二"], "columns": ["姓名", "年龄", "关系"]}
```

```json
{"type": "table_dropdown", "title": "各项目状态",
 "rows": ["项目 A", "项目 B"],
 "columns": [
   {"label": "进度", "options": ["未开始", "进行中", "已完成"]},
   {"label": "优先级", "options": ["高", "中", "低"]}
 ]}
```

### 结构组件

```json
{"type": "paragraph", "title": "说明", "description": "<p>请认真填写以下内容，谢谢！</p>"}
```

```json
{"type": "page_break", "title": ""}
```

分页组件将题目按页分隔；全部题目隐藏的页会自动跳过。

## 4. 常用模板

### 满意度调查

```json
[
  {"type": "single_choice", "title": "你所在的部门", "required": true, "options": ["研发", "产品", "运营", "其他"]},
  {"type": "single_choice", "title": "你使用产品的时长", "required": true, "options": ["3 个月以内", "3–12 个月", "1 年以上"]},
  {"type": "nps", "title": "你向朋友推荐我们的可能性有多大？"},
  {"type": "matrix_single", "title": "请评价以下方面", "rows": ["易用性", "功能完整性", "客服响应"], "options": ["很满意", "满意", "一般", "不满意", "很不满意"]},
  {"type": "textarea", "title": "还有什么建议？", "max_length": 1000}
]
```

### 活动报名

```json
[
  {"type": "fill_blank", "title": "姓名", "required": true, "max_length": 30},
  {"type": "fill_blank", "title": "手机号", "required": true, "max_length": 20},
  {"type": "dropdown", "title": "是否参加晚宴", "required": true, "options": ["是", "否"]},
  {"type": "textarea", "title": "备注", "max_length": 300}
]
```

## 5. 注意事项

- 生成题目后先复述给用户确认，再创建/发布；
- 已有答卷时禁用删除、修改题型；对已有题目做修改时保留原 `id`；
- 编辑已有答卷的问卷时，选择题不得删除已被作答的选项，改为 `is_hidden: true`；
- 普通问卷不要求分值/正确答案；`score`、`answer`、`correct_answer`、`analysis` 会被忽略。
