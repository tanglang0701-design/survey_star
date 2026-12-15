import pytest

from survey_mcp.auth import ToolError
from survey_mcp.convert import (
    convert_question,
    convert_questions,
    parse_questions_jsonl,
    resolve_questions,
)


def test_normal_single_choice_options_normalized():
    q = convert_question(
        {"type": "single_choice", "title": "部门", "required": True, "options": ["研发", "产品"]},
        "normal",
    )
    assert q["type"] == "single_choice"
    assert q["required"] is True
    opts = q["config"]["options"]
    assert [o["label"] for o in opts] == ["研发", "产品"]
    assert all(o["id"].startswith("o_") for o in opts)
    assert q["correct_answer"] is None
    assert q["score"] == 0.0


def test_convert_preserves_existing_ids():
    q = convert_question(
        {
            "id": 12,
            "type": "single_choice",
            "title": "性别",
            "options": [
                {"id": "o_old1", "label": "男"},
                {"id": "o_old2", "label": "女", "is_hidden": True},
            ],
        },
        "normal",
    )
    assert q["id"] == 12
    assert [o["id"] for o in q["config"]["options"]] == ["o_old1", "o_old2"]
    assert q["config"]["options"][1]["is_hidden"] is True


def test_normal_all_types_convert():
    questions = [
        {"type": "multi_choice", "title": "多选", "options": ["A", "B", "C"]},
        {"type": "dropdown", "title": "下拉", "options": ["A", "B"]},
        {"type": "fill_blank", "title": "填空", "max_length": 100, "placeholder": "p"},
        {"type": "textarea", "title": "多行", "max_length": 1000},
        {"type": "ranking", "title": "排序", "options": ["A", "B"]},
        {"type": "nps", "title": "NPS", "min_label": "低", "max_label": "高"},
        {"type": "datetime", "title": "日期", "mode": "datetime", "min": "2026-01-01T00:00", "max": ""},
        {"type": "matrix_fill", "title": "矩阵填空", "rows": ["r1", "r2"], "columns": ["c1", "c2"]},
        {"type": "matrix_single", "title": "矩阵单选", "rows": ["r1"], "options": ["o1", "o2"]},
        {"type": "matrix_multi", "title": "矩阵多选", "rows": ["r1"], "options": ["o1", "o2"]},
        {"type": "table_fill", "title": "表格填空", "rows": ["r1"], "columns": ["c1"]},
        {
            "type": "table_dropdown",
            "title": "表格下拉",
            "rows": ["r1"],
            "columns": [{"label": "评价", "options": ["好", "差"]}],
        },
        {"type": "paragraph", "title": "说明", "description": "<p>hi</p>"},
        {"type": "page_break", "title": ""},
    ]
    converted = convert_questions(questions, "normal")
    assert len(converted) == 14
    assert converted[0]["config"]["options"][0]["id"].startswith("o_")
    assert converted[2]["config"] == {"max_length": 100, "placeholder": "p"}
    assert converted[5]["config"]["min_label"] == "低"
    assert converted[6]["config"]["mode"] == "datetime"
    assert [r["label"] for r in converted[7]["config"]["rows"]] == ["r1", "r2"]
    assert [c["label"] for c in converted[7]["config"]["columns"]] == ["c1", "c2"]
    assert [o["label"] for o in converted[11]["config"]["columns"][0]["options"]] == ["好", "差"]
    assert converted[12]["config"] == {}
    assert converted[13]["config"] == {}


def test_exam_single_choice_answer_label_maps_to_option_id():
    q = convert_question(
        {
            "type": "single_choice",
            "title": "1+1=?",
            "score": 10,
            "options": ["1", "2", "3"],
            "answer": "2",
            "analysis": "算术",
        },
        "exam",
    )
    opts = q["config"]["options"]
    assert q["correct_answer"] == {"answer": opts[1]["id"]}
    assert q["score"] == 10.0
    assert q["analysis"] == "算术"


def test_exam_multi_choice_answer_labels_and_correct_flags():
    q = convert_question(
        {
            "type": "multi_choice",
            "title": "多选",
            "score": 5,
            "options": ["A", "B", "C"],
            "answer": ["A", "C"],
        },
        "exam",
    )
    opts = q["config"]["options"]
    assert q["correct_answer"] == {"answer": [opts[0]["id"], opts[2]["id"]]}

    q2 = convert_question(
        {
            "type": "multi_choice",
            "title": "多选",
            "score": 5,
            "options": [{"label": "A"}, {"label": "B", "correct": True}],
        },
        "exam",
    )
    assert q2["correct_answer"] == {"answer": [q2["config"]["options"][1]["id"]]}


def test_exam_true_false_answer():
    q = convert_question(
        {"type": "true_false", "title": "判断", "score": 5, "answer": True},
        "exam",
    )
    assert q["correct_answer"] == {"answer": "true"}
    assert q["config"]["true_label"] == "正确"
    q2 = convert_question(
        {"type": "true_false", "title": "判断", "score": 5, "answer": "错误"},
        "exam",
    )
    assert q2["correct_answer"] == {"answer": "false"}


def test_exam_fill_blank_blanks_and_auto_score():
    q = convert_question(
        {
            "type": "fill_blank",
            "title": "填空",
            "blanks": [
                {"answer": "北京", "score": 5, "match": "contains"},
                {"answer": "上海", "score": 5, "ignore_case": True},
            ],
        },
        "exam",
    )
    blanks = q["config"]["blanks"]
    assert len(blanks) == 2
    assert all(b["id"].startswith("b_") for b in blanks)
    assert blanks[0]["match"] == "contains"
    assert blanks[1]["ignore_case"] is True
    assert q["score"] == 10.0
    assert q["correct_answer"] is None


def test_exam_essay_and_basic_info():
    essay = convert_question(
        {"type": "essay", "title": "简答", "score": 20, "analysis": "参考"},
        "exam",
    )
    assert essay["score"] == 20.0 and essay["analysis"] == "参考"
    assert essay["correct_answer"] is None

    # 基础信息题在考试中无论是否传分值/答案都清零
    basic = convert_question(
        {"type": "text_input", "title": "姓名", "required": True, "score": 5, "answer": "x"},
        "exam",
    )
    assert basic["score"] == 0.0
    assert basic["correct_answer"] is None
    assert basic["analysis"] == ""

    basic_drop = convert_question(
        {"type": "dropdown", "title": "部门", "options": ["研发", "产品"]},
        "exam",
    )
    assert basic_drop["score"] == 0.0
    assert basic_drop["correct_answer"] is None


def test_explicit_correct_answer_passthrough_and_errors():
    q = convert_question(
        {
            "type": "single_choice",
            "title": "x",
            "score": 5,
            "options": [{"id": "o_1", "label": "A"}, {"id": "o_2", "label": "B"}],
            "correct_answer": {"answer": "o_2"},
        },
        "exam",
    )
    assert q["correct_answer"] == {"answer": "o_2"}

    with pytest.raises(ToolError):
        convert_question(
            {"type": "single_choice", "title": "x", "score": 5, "options": ["A"], "answer": "C"},
            "exam",
        )
    with pytest.raises(ToolError):
        convert_question(
            {"type": "single_choice", "title": "x", "score": 5, "options": ["A", "A"], "answer": "A"},
            "exam",
        )
    with pytest.raises(ToolError):
        convert_question({"type": "true_false", "title": "x", "score": 5, "answer": "maybe"}, "exam")
    with pytest.raises(ToolError):
        convert_question({"type": "single_choice", "title": "x", "options": []}, "normal")
    with pytest.raises(ToolError):
        convert_question({"type": "essay", "title": "x", "score": 5}, "normal")


def test_jsonl_parsing_and_resolution():
    text = """
    # comment
    {"type":"single_choice","title":"颜色","options":["红","蓝"]}

    {"type":"textarea","title":"建议"}
    """
    qs = parse_questions_jsonl(text)
    assert len(qs) == 2 and qs[0]["title"] == "颜色"

    with pytest.raises(ToolError):
        parse_questions_jsonl("{bad json}")
    with pytest.raises(ToolError):
        parse_questions_jsonl("[]")
    with pytest.raises(ToolError):
        parse_questions_jsonl("# only comment")
    with pytest.raises(ToolError):
        resolve_questions([{"type": "textarea", "title": "x"}], text, required=True)
    with pytest.raises(ToolError):
        resolve_questions(None, None, required=True)
    assert resolve_questions(None, text, required=False)[1]["title"] == "建议"
