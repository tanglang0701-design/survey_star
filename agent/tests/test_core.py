from agent_server.billing import UsageTracker, compute_points
from agent_server.engine.ask import AskOption, AskQuestion, _format_ask_result
from agent_server.engine.tool_meta import (
    build_approval_payload,
    extract_artifact,
    summarize_args,
    summarize_result,
)
from agent_server.rag.sparse import sparse_vector, tokenize
from agent_server.rag.splitter import parse_frontmatter, split_document


def test_frontmatter_and_split():
    raw = """---
title: 测试文档
summary: 一段摘要
tags: 考试, 判分
keywords: 考试, 分数
order: 2
---

# 测试文档

概述段落。

## 一、基础

### 1.1 小节A

内容A。

### 1.2 小节B

内容B。

## 二、设置

设置说明。
"""
    meta, body = parse_frontmatter(raw)
    assert meta["title"] == "测试文档"
    assert meta["tags"] == ["考试", "判分"]
    assert meta["order"] == 2
    doc = split_document("test-doc", raw)
    assert doc.doc_id == "test-doc"
    assert doc.title == "测试文档"
    assert len(doc.parents) >= 3
    assert len(doc.chunks) >= 3
    paths = [c.section_path for c in doc.chunks]
    assert any("一、基础" in p for p in paths)
    assert all(c.parent_id for c in doc.chunks)
    # 稳定 ID
    doc2 = split_document("test-doc", raw)
    assert [c.chunk_id for c in doc.chunks] == [c.chunk_id for c in doc2.chunks]


def test_sparse_vector_deterministic():
    a = sparse_vector("如何发布问卷并获取分享链接")
    b = sparse_vector("如何发布问卷并获取分享链接")
    assert a == b
    assert len(a["indices"]) == len(a["values"]) > 0
    assert tokenize("发布问卷") != []


def test_billing_points():
    tracker = UsageTracker()
    tracker.add_llm({"input_tokens": 900, "output_tokens": 100}, {})
    usage = tracker.to_dict()
    assert usage["total_tokens"] == 1000
    assert compute_points(usage) == 1
    tracker.add_llm({"input_tokens": 1500, "output_tokens": 500}, {})
    assert compute_points(tracker.to_dict()) == 3
    assert compute_points({"total_tokens": 1}) == 1
    assert compute_points({"total_tokens": 0}) == 0


def test_approval_payload_templates():
    detail = {"id": 5, "title": "员工满意度", "type": "normal", "status": "draft", "has_responses": False}
    p = build_approval_payload("publish", detail)
    assert p["title"] == "是否发布问卷？"
    assert p["action"] == "publish_survey"
    assert "员工满意度" in p["summary"][0]
    p2 = build_approval_payload("close", {**detail, "status": "published", "has_responses": True})
    assert p2["title"] == "是否关闭问卷？"
    assert "已有答卷" in p2["summary"][0]


def test_artifact_extract_and_summary():
    obj = {
        "id": 12,
        "title": "羽毛球活动报名表",
        "type": "normal",
        "status": "draft",
        "slug": "abc12345",
        "questions": [{"id": 1}],
    }
    art = extract_artifact("create_survey", obj)
    assert art and art["survey_id"] == 12 and art["question_count"] == 1
    assert extract_artifact("list_surveys", {"items": []}) is None
    assert "羽毛球" in summarize_result("create_survey", obj, obj)
    s, trimmed = summarize_args("create_survey", {"title": "羽毛球活动报名表"})
    assert "羽毛球" in s and trimmed["title"] == "羽毛球活动报名表"


def test_ask_result_format():
    q = AskQuestion(
        id="scope",
        header="调查对象",
        title="发放范围？",
        type="single",
        options=[AskOption(value="all", label="全体员工"), AskOption(value="dept", label="指定部门")],
    )
    text = _format_ask_result([q], {"mode": "form", "answers": {"scope": {"selected": ["all"], "other": "补充"}}})
    assert "全体员工" in text and "补充" in text
    assert "跳过" in _format_ask_result([q], {"mode": "skip"})
    assert "直接" in _format_ask_result([q], {"mode": "text", "text": "我补充"})
