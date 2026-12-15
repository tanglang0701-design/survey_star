from __future__ import annotations

import json
import logging
import re
from typing import Any

logger = logging.getLogger("agent.tools")

DISPLAY_NAMES: dict[str, str] = {
    "list_surveys": "查看问卷列表",
    "get_survey": "读取问卷详情",
    "create_survey": "创建问卷/考试",
    "update_survey": "修改问卷设置",
    "save_design": "保存题目设计",
    "publish_survey": "发布问卷",
    "close_survey": "关闭问卷",
    "reopen_survey": "重新发布",
    "duplicate_survey": "复制问卷",
    "create_webpage": "创建网页",
    "get_webpage_html": "读取网页 HTML",
    "save_webpage_html": "保存网页 HTML",
    "get_stats": "查看统计",
    "list_responses": "查看答卷列表",
    "get_response": "查看答卷详情",
    "grade_response": "提交主观题阅卷",
    "export_responses": "导出答卷",
    "cross_tabulate": "交叉分析",
    "list_text_answers": "查看文本答案",
    "get_report_data": "获取报告数据",
    "search_help": "检索帮助文档",
    "ask_user": "询问补充信息",
    "task": "委派子代理",
    "ls": "列出文件",
    "read_file": "读取文件",
    "write_file": "写入文件",
    "edit_file": "编辑文件",
    "glob": "查找文件",
    "grep": "搜索文件内容",
}

ALLOWED_MCP_TOOLS = [
    "list_surveys",
    "get_survey",
    "publish_survey",
    "close_survey",
    "reopen_survey",
    "duplicate_survey",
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
]
DROP_MCP_TOOLS = {"get_me", "get_ai_points", "get_guide"}

SUBAGENT_NAMES = {"survey_builder", "webpage_builder", "report_analyst"}

# 仅“创建/修改/发布”类写操作生成产物卡片；get_survey 等只读查询（如分析报告时查找问卷）
# 不应产生可预览的产物卡片
ARTIFACT_TOOLS = {
    "create_survey",
    "update_survey",
    "save_design",
    "publish_survey",
    "close_survey",
    "reopen_survey",
    "duplicate_survey",
    "create_webpage",
    "save_webpage_html",
}

APPROVAL_ACTIONS = {
    "publish_survey": "publish",
    "close_survey": "close",
    "reopen_survey": "reopen",
}

TYPE_LABELS = {"normal": "问卷", "exam": "考试", "webpage": "网页"}
STATUS_LABELS = {"draft": "草稿", "published": "已发布", "closed": "已关闭"}


def truncate_value(value: Any, max_bytes: int) -> Any:
    try:
        text = json.dumps(value, ensure_ascii=False, default=str)
    except Exception:  # noqa: BLE001
        return str(value)[:max_bytes]
    if len(text.encode("utf-8")) <= max_bytes:
        return value
    return {"_truncated": True, "preview": text[: max_bytes // 2]}


def output_to_content(output: Any) -> Any:
    """把回调 on_tool_end 的 output 转成 str/dict/list。"""
    if hasattr(output, "content") and not isinstance(output, (str, dict, list)):
        output = getattr(output, "content")
    if isinstance(output, str):
        return output
    if isinstance(output, list):
        parts: list[str] = []
        for item in output:
            if isinstance(item, dict):
                if item.get("type") == "text" and isinstance(item.get("text"), str):
                    parts.append(item["text"])
                elif "text" in item and isinstance(item["text"], str):
                    parts.append(item["text"])
                else:
                    parts.append(json.dumps(item, ensure_ascii=False, default=str))
            elif isinstance(item, str):
                parts.append(item)
            else:
                parts.append(str(item))
        return "\n".join(parts)
    if isinstance(output, dict):
        return output
    return str(output)


def parse_output_obj(output: Any) -> Any:
    content = output_to_content(output)
    if isinstance(content, (dict, list)):
        return content
    text = str(content).strip()
    if text and text[0] in "[{":
        try:
            return json.loads(text)
        except Exception:  # noqa: BLE001
            return None
    return None


def summarize_args(name: str, args: dict) -> tuple[str, Any]:
    if not isinstance(args, dict):
        return "", None
    args = {k: v for k, v in args.items() if v is not None}
    summary = ""
    if "title" in args and isinstance(args["title"], str):
        summary = f"《{args['title'][:30]}》"
    elif "survey_id" in args:
        summary = f"问卷 #{args['survey_id']}"
    elif "topic" in args:
        summary = str(args["topic"])
    elif "query" in args:
        summary = str(args["query"])[:40]
    elif "subagent_type" in args:
        summary = str(args["subagent_type"])
    elif "file_path" in args:
        summary = str(args["file_path"])
    elif "path" in args and args.get("path") is not None:
        summary = str(args["path"])
        if "pattern" in args and args.get("pattern"):
            summary = f"{summary} · {args['pattern']}"
    elif args:
        for k in ("keyword", "type", "status", "format", "page", "page_size"):
            if k in args and args[k] not in (None, ""):
                summary = f"{k}={args[k]}"
                break
    return summary[:120], truncate_value(args, 4096)


def extract_artifact(name: str, obj: Any) -> dict | None:
    if name not in ARTIFACT_TOOLS or not isinstance(obj, dict):
        return None
    if "id" not in obj or "title" not in obj:
        return None
    try:
        survey_id = int(obj["id"])
    except Exception:  # noqa: BLE001
        return None
    survey_type = str(obj.get("type") or "normal")
    status = str(obj.get("status") or "draft")
    questions = obj.get("questions")
    qcount = len(questions) if isinstance(questions, list) else None
    slug = obj.get("slug")
    public_url = obj.get("public_url") or (f"/f/{slug}" if slug and status == "published" else None)
    return {
        "survey_id": survey_id,
        "type": survey_type,
        "title": str(obj.get("title") or f"未命名{TYPE_LABELS.get(survey_type, '问卷')}")[:255],
        "status": status,
        "slug": slug,
        "public_url": public_url,
        "question_count": qcount,
    }


def summarize_result(name: str, output: Any, obj: Any) -> str:
    content = output_to_content(output)
    if isinstance(obj, dict):
        if name in ARTIFACT_TOOLS and "id" in obj and "title" in obj:
            tlabel = TYPE_LABELS.get(str(obj.get("type") or ""), "问卷")
            slabel = STATUS_LABELS.get(str(obj.get("status") or ""), "")
            extra = f"：{obj['public_url']}" if obj.get("public_url") else ""
            return f"《{str(obj.get('title'))[:40]}》（{tlabel}，{slabel}）{extra}"[:200]
        if name == "list_surveys":
            items = obj.get("items")
            if isinstance(items, list):
                return f"共 {len(items)} 份"
        if name in ("get_survey",):
            return f"已读取《{str(obj.get('title') or '')[:40]}》"
        if name in ("get_stats", "cross_tabulate", "get_report_data"):
            return "已获取分析数据"
        if name == "list_responses":
            total = obj.get("total")
            return f"共 {total} 份答卷" if total is not None else "已获取答卷列表"
        if name == "export_responses":
            return "已生成导出数据"
        if name == "search_help":
            return "已检索帮助文档"
        if name == "ask_user":
            return "已收到补充信息"
    text_preview = str(content).strip()
    if name == "read_file":
        m = re.search(r"@@\s*lines\s+\d+-\d+\s+of\s+(\d+)\s*@@", text_preview)
        return f"已读取 {m.group(1)} 行" if m else "已读取文件"
    if name == "write_file":
        return "已写入文件"
    if name == "edit_file":
        return "已编辑文件"
    if name == "ls":
        return "已列出目录"
    if name == "glob":
        return "已查找文件"
    if name == "grep":
        return "已搜索文件内容"
    if name == "task":
        return "子代理已完成任务"
    if name == "get_webpage_html":
        return f"已读取网页 HTML（{len(str(content))} 字符）"
    if name == "save_webpage_html":
        return "已保存网页 HTML"
    if name == "search_help":
        return "已检索帮助文档"
    text = str(content).strip().replace("\n", " ")
    return text[:100] if text else "完成"


def build_approval_payload(action: str, detail: dict | None) -> dict:
    d = detail or {}
    survey_type = str(d.get("type") or "normal")
    tlabel = TYPE_LABELS.get(survey_type, "问卷")
    status = str(d.get("status") or "draft")
    slabel = STATUS_LABELS.get(status, status)
    title = str(d.get("title") or f"未命名{tlabel}")
    survey_id = d.get("id")
    has_responses = bool(d.get("has_responses"))
    response_count = d.get("response_count")
    count_piece = ""
    if has_responses:
        count_piece = f"，已收到 {response_count} 份答卷" if response_count is not None else "，已有答卷"
    tool_map = {"publish": "publish_survey", "close": "close_survey", "reopen": "reopen_survey"}
    if action == "publish":
        payload_title = f"是否发布{tlabel}？"
        action_label = f"发布{tlabel}"
        summary = [
            f"发布{tlabel}：《{title}》（{slabel}{count_piece}）",
            "发布后拿到链接的答题者即可填写。",
        ]
    elif action == "close":
        payload_title = f"是否关闭{tlabel}？"
        action_label = f"关闭{tlabel}"
        summary = [
            f"关闭{tlabel}：《{title}》（{slabel}{count_piece}）",
            "关闭后填写者将无法继续访问和提交。",
        ]
    else:
        payload_title = f"是否重新发布{tlabel}？"
        action_label = f"重新发布{tlabel}"
        summary = [
            f"重新发布{tlabel}：《{title}》（{slabel}）",
            "重新发布后原分享链接将恢复可用。",
        ]
    args = {"survey_id": survey_id} if survey_id is not None else {}
    return {
        "title": payload_title,
        "action": tool_map.get(action, action),
        "action_label": action_label,
        "summary": summary,
        "args": args,
        "details": {
            "survey_id": survey_id,
            "title": title,
            "type": survey_type,
            "status": status,
            "has_responses": has_responses,
        },
    }
