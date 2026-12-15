import asyncio
from pathlib import Path

from survey_mcp.config import GUIDE_TOPICS
from survey_mcp.server import INSTRUCTIONS, mcp

EXPECTED_TOOLS = {
    "get_me",
    "list_surveys",
    "get_survey",
    "publish_survey",
    "close_survey",
    "reopen_survey",
    "duplicate_survey",
    "get_ai_points",
    "get_guide",
    "create_survey",
    "update_survey",
    "save_design",
    "create_webpage",
    "get_webpage_html",
    "save_webpage_html",
    "get_stats",
    "list_responses",
    "get_response",
    "grade_response",
    "export_responses",
    "cross_tabulate",
    "list_text_answers",
    "get_report_data",
}


def test_tool_set_is_complete_and_has_no_delete():
    tools = asyncio.run(mcp.list_tools())
    names = {t.name for t in tools}
    assert names == EXPECTED_TOOLS
    assert len(names) == 23
    assert not any("delete" in name or "remove" in name for name in names)


def test_instructions_cover_key_rules_and_guides():
    assert '必须先调用 get_guide' not in INSTRUCTIONS
    assert '处理任何任务前，先调用 get_guide' not in INSTRUCTIONS
    assert '不必先调用 get_guide' in INSTRUCTIONS
    assert 'get_guide(topic="question-types")' in INSTRUCTIONS
    assert 'topic="exam"' in INSTRUCTIONS
    assert 'get_guide(topic="webpage")' in INSTRUCTIONS
    assert 'get_guide(topic="report")' in INSTRUCTIONS
    assert 'g.alicdn.com' in INSTRUCTIONS
    assert 'localStorage' in INSTRUCTIONS
    assert '发布前' in INSTRUCTIONS or '明确确认' in INSTRUCTIONS
    for section in ('执行摘要', '样本与方法', '关键指标', '分题洞察', '交叉分析', '开放题主题', '结论与建议'):
        assert section in INSTRUCTIONS
    assert GUIDE_TOPICS == ("usage", "question-types", "exam", "webpage", "report")


def test_tool_descriptions_inline_cheatsheet_and_do_not_require_guide():
    tools = asyncio.run(mcp.list_tools())
    by_name = {t.name: t for t in tools}
    create = by_name["create_survey"]
    desc = create.description or ""
    assert "get_guide" in desc
    assert "必须先调用" not in desc and "请先调用" not in desc
    assert "可再调用 get_guide" in desc
    assert '"type":"single_choice"' in desc
    # 常用与复杂题型字段都出现在工具说明中，避免生成前必须查文档
    for phrase in ("matrix_fill", "table_dropdown", "blanks", "textarea", "essay", "true_false", "settings"):
        assert phrase in desc, f"create_survey description missing {phrase}"

    save = by_name["save_design"]
    save_desc = save.description or ""
    assert "create_survey" in save_desc and "get_guide" in save_desc
    assert "必须先调用" not in save_desc and "请先阅读" not in save_desc

    guide = by_name["get_guide"]
    assert "按需" in (guide.description or "")
    for topic in GUIDE_TOPICS:
        assert topic in (guide.description or "")

    webpage = by_name["create_webpage"]
    wp_desc = webpage.description or ""
    assert "g.alicdn.com" in wp_desc
    assert "必须先调用" not in wp_desc
    assert "再调用 get_guide" in wp_desc

    report = by_name["get_report_data"]
    report_desc = report.description or ""
    assert "请先调用" not in report_desc
    assert "7 节" in report_desc
    assert "再调用 get_guide" in report_desc


def test_skill_md_contains_inline_format_and_optional_guide():
    skill = (Path(__file__).resolve().parents[2] / "skills" / "surveystar" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "题型格式速查" in skill
    for phrase in ("single_choice", "multi_choice", "matrix_fill", "table_dropdown", "blanks", "essay", "text_input"):
        assert phrase in skill
    assert '先调用 `get_guide(topic="usage")`' not in skill
    assert "生成题目之前先调用" not in skill
    assert "必须先调用" not in skill
    assert "7 节" in skill

