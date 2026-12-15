# 帮助中心文档维护说明

本目录（`help/`）存放 surveyStar 帮助中心的 Markdown 文档与配图，同时作为后续 AI 问答（RAG）知识库的原始文档来源。

## 目录结构

```
help/
├─ README.md            # 本维护说明（不会出现在帮助中心列表中）
├─ getting-started.md   # 帮助文档，文件名（不含 .md）即文档 slug
├─ ...
└─ images/              # 帮助文档引用的图片
   ├─ workflow.png
   ├─ exam-flow.png
   └─ editor-layout.png
```

## 新增一篇帮助文档

1. 在 `help/` 根目录新建 `<slug>.md`，`slug` 仅使用字母、数字、下划线或连字符（例如 `exam-guide.md`）。
2. 在文件顶部填写 frontmatter（YAML 子集，逐行 `key: value`）：

```markdown
---
title: 文档标题              # 必填，缺省时取一级标题或文件名
summary: 一句话摘要          # 用于列表展示与 RAG 召回
order: 10                    # 排序值，越小越靠前
tags: 入门, 快速开始          # 分类标签，中英文逗号分隔
keywords: 注册, 登录, 新建问卷  # 检索关键词，中英文逗号分隔；会用于帮助中心搜索与后续 RAG
updated: 2026-12-14          # 更新日期（可选，缺省取文件修改时间）
---

# 文档标题

正文使用标准 Markdown（支持表格、列表、代码块、引用、图片、链接）。
```

3. 图片放到 `help/images/`，在 Markdown 中用相对路径引用即可：`![说明](images/workflow.png)`。网页端会自动把相对路径映射到 `/api/v1/help/assets/images/workflow.png`。
4. 保存后**无需重启后端或重新构建前端**，帮助中心刷新即可看到新文档（后端每次请求都会扫描 `help/` 目录并解析 frontmatter）。建议不要删除或改动已有文档的 slug，避免外部链接失效。

> 规则：`README.md` 与以 `_` 开头的 Markdown 文件不会出现在帮助文档列表中；`images/` 目录只读，不会作为文档解析。

## 配图生成

`images/` 下的流程示意图由脚本生成，可修改脚本后重新运行：

```bash
cd frontend
node scripts/gen_help_images.mjs
```

## 帮助接口（供网页与后续 RAG 使用）

所有接口位于 `/api/v1/help`，无需登录：

| 接口 | 说明 |
| --- | --- |
| `GET /api/v1/help/docs` | 文档列表（仅元数据：slug、title、summary、order、tags、keywords、updated），按 order 排序 |
| `GET /api/v1/help/docs/{slug}` | 单篇文档：元数据 + `content`（去除 frontmatter 的原始 Markdown 正文） |
| `GET /api/v1/help/assets/{path}` | 帮助图片等静态资源，仅允许访问 `help/` 目录内的图片文件（png/jpg/jpeg/gif/webp/svg） |
| `GET /api/v1/help/rag` | **RAG 语料接口**：返回全部文档的元数据与完整 Markdown 正文 |

### RAG 语料格式示例

`GET /api/v1/help/rag` 返回：

```json
{
  "generated_at": "2026-12-14T14:30:00+00:00",
  "count": 10,
  "items": [
    {
      "id": "exam-guide",
      "title": "考试功能指南",
      "summary": "考试题型、自动判分与人工阅卷规则……",
      "tags": ["考试", "判分", "阅卷"],
      "keywords": ["考试", "自动判分", "人工阅卷"],
      "order": 4,
      "updated": "2026-12-14",
      "content": "# 考试功能指南\n\n……（Markdown 正文）"
    }
  ]
}
```

后续接入 AI 时的建议：

- 以 `id` 作为文档标识，按 Markdown 的 `##` / `###` 标题切分为知识片段（chunk），每个片段保留 `id`、标题路径（如 `考试功能指南 > 三、考试设置`）与文档 `title/summary/keywords` 作为元数据，便于生成引用来源；
- 文档更新后调用 `/api/v1/help/rag` 重新构建或增量更新向量索引即可，无需改动前端帮助中心。
