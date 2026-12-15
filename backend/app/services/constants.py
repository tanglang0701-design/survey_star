SURVEY_TYPES = ("normal", "exam", "webpage")

QUESTION_TYPES_BY_SURVEY: dict[str, list[str]] = {
    "normal": [
        "single_choice",
        "multi_choice",
        "dropdown",
        "fill_blank",
        "textarea",
        "ranking",
        "nps",
        "datetime",
        "matrix_fill",
        "matrix_single",
        "matrix_multi",
        "table_fill",
        "table_dropdown",
        "page_break",
        "paragraph",
    ],
    # 考试：客观题/填空/简答（计分）+ 基础信息题（不计分：单行文本/下拉选择/多行文本）
    "exam": [
        "single_choice",
        "multi_choice",
        "true_false",
        "fill_blank",
        "essay",
        "text_input",
        "dropdown",
        "textarea",
    ],
    # 网页类型不再使用区块题目，而是整份 HTML 内容（存 survey_pages 表）
    "webpage": [],
}

# 考试中的基础信息题型（不计分、无正确答案，仅收集信息）
EXAM_BASIC_TYPES = {"text_input", "dropdown", "textarea"}

# 考试中参与计分的题型
EXAM_GRADED_TYPES = {"single_choice", "multi_choice", "true_false", "fill_blank", "essay"}

# 网页类型 HTML 内容大小上限：1.00 MB
MAX_HTML_BYTES = 1024 * 1024

# 无作答内容的结构组件 / 展示区块
NON_ANSWERABLE_TYPES = {
    "page_break",
    "paragraph",
    "heading",
    "richtext",
    "image",
    "button",
    "divider",
}

CHOICE_TYPES = {"single_choice", "multi_choice", "dropdown", "ranking"}
MATRIX_TYPES = {"matrix_fill", "matrix_single", "matrix_multi"}
TABLE_TYPES = {"table_fill", "table_dropdown"}

# 计入有效答卷的状态（expired / in_progress 不计入统计）
VALID_RESPONSE_STATUSES = ("submitted", "grading", "graded")


def default_settings(survey_type: str) -> dict:
    if survey_type == "exam":
        return {
            "duration_minutes": 0,
            # 0 表示不设置及格线（不要求最低分数）
            "pass_score": 0,
            "shuffle_questions": False,
            "shuffle_options": False,
            "show_score": True,
            "show_answer": True,
        }
    if survey_type == "normal":
        return {"submit_text": "感谢您的参与！"}
    return {}
