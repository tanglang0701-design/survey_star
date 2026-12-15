"""AI 友好题目格式 ↔ surveyStar 后端题目结构转换。"""
import copy
import json
import uuid
from typing import Any

from survey_mcp.auth import ToolError

NORMAL_TYPES = (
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
)
EXAM_TYPES = (
    "single_choice",
    "multi_choice",
    "true_false",
    "fill_blank",
    "essay",
    "text_input",
    "dropdown",
    "textarea",
)
EXAM_BASIC_TYPES = {"text_input", "dropdown", "textarea"}
EXAM_GRADED_TYPES = {"single_choice", "multi_choice", "true_false", "fill_blank", "essay"}


def _gen(prefix: str) -> str:
    return f"{prefix}{uuid.uuid4().hex[:12]}"


def _normalize_items(raw_items: Any, prefix: str, field: str) -> list[dict]:
    if not isinstance(raw_items, list):
        raise ToolError(f"{field} 必须是字符串或对象数组")
    if not raw_items:
        raise ToolError(f"{field} 不能为空")
    out = []
    for idx, item in enumerate(raw_items):
        if isinstance(item, str):
            label, oid, is_hidden = item, _gen(prefix), False
        elif isinstance(item, dict):
            label = str(item.get("label", item.get("title", "")))
            oid = str(item.get("id") or _gen(prefix))
            is_hidden = bool(item.get("is_hidden", False))
        else:
            raise ToolError(f"{field}[{idx}] 必须是字符串或对象")
        if not label.strip():
            raise ToolError(f"{field}[{idx}] 的文案不能为空")
        out.append({"id": oid, "label": label, "is_hidden": is_hidden})
    return out


def _normalize_options(raw_options: Any, field: str = "options") -> tuple[list[dict], list[int]]:
    if not isinstance(raw_options, list):
        raise ToolError(f"{field} 必须是字符串或对象数组")
    if not raw_options:
        raise ToolError(f"{field} 不能为空")
    options: list[dict] = []
    correct_indices: list[int] = []
    for idx, item in enumerate(raw_options):
        if isinstance(item, str):
            label = item
            oid = _gen("o_")
            is_hidden = False
            correct = False
        elif isinstance(item, dict):
            label = str(item.get("label", item.get("title", "")))
            oid = str(item.get("id") or _gen("o_"))
            is_hidden = bool(item.get("is_hidden", False))
            correct = bool(item.get("correct", False))
        else:
            raise ToolError(f"{field}[{idx}] 必须是字符串或对象")
        if not label.strip():
            raise ToolError(f"{field}[{idx}] 的文案不能为空")
        options.append({"id": oid, "label": label, "is_hidden": is_hidden})
        if correct:
            correct_indices.append(len(options) - 1)
    return options, correct_indices


def _explicit_correct_answer(raw: dict) -> dict | None:
    ca = raw.get("correct_answer")
    if ca is None:
        return None
    if not isinstance(ca, dict):
        raise ToolError('correct_answer 必须是对象，例如 {"answer": "o_xxxx"} 或 {"answer": ["o_1","o_2"]}')
    return copy.deepcopy(ca)


def _match_option(options: list[dict], value: Any) -> str:
    if not isinstance(value, str):
        raise ToolError("answer 需为正确选项的文本（字符串），例如 \"北京\"")
    v = value.strip()
    by_label = [o for o in options if o["label"].strip() == v]
    if len(by_label) == 1:
        return str(by_label[0]["id"])
    if len(by_label) > 1:
        raise ToolError(
            f"answer「{value}」匹配到多个同名选项；请让选项文案唯一，或改用 correct_answer 传选项 ID"
        )
    by_id = [o for o in options if str(o["id"]) == value]
    if len(by_id) == 1:
        return str(by_id[0]["id"])
    labels = [o["label"] for o in options]
    raise ToolError(f"answer「{value}」未匹配到任何选项；可选选项：{labels}")


def _resolve_choice_answer(
    qtype: str,
    options: list[dict],
    correct_indices: list[int],
    raw: dict,
) -> dict | None:
    explicit = _explicit_correct_answer(raw)
    if explicit is not None:
        return explicit

    if qtype in ("single_choice", "dropdown"):
        if raw.get("answer") is not None:
            return {"answer": _match_option(options, raw["answer"])}
        if correct_indices:
            if len(correct_indices) != 1:
                raise ToolError("单选题只能标记一个 correct: true 的选项")
            return {"answer": str(options[correct_indices[0]]["id"])}
        return None

    if qtype == "multi_choice":
        if raw.get("answer") is not None:
            val = raw["answer"]
            if isinstance(val, str):
                labels = [val]
            elif isinstance(val, list) and val and all(isinstance(x, str) for x in val):
                labels = val
            else:
                raise ToolError("多选题 answer 需为选项文本数组，例如 [\"A\", \"C\"]")
            ids: list[str] = []
            for label in labels:
                oid = _match_option(options, label)
                if oid not in ids:
                    ids.append(oid)
            return {"answer": ids}
        if correct_indices:
            ids = [str(options[i]["id"]) for i in correct_indices]
            return {"answer": ids}
        return None
    return None


def _resolve_true_false_answer(raw: dict, cfg: dict) -> dict | None:
    explicit = _explicit_correct_answer(raw)
    if explicit is not None:
        return explicit
    val = raw.get("answer")
    if val is None:
        return None
    true_label = str(cfg.get("true_label") or "正确")
    false_label = str(cfg.get("false_label") or "错误")
    if isinstance(val, bool):
        return {"answer": "true" if val else "false"}
    if isinstance(val, str):
        v = val.strip()
        if v in (true_label, "正确", "对", "是", "true", "True", "T", "t"):
            return {"answer": "true"}
        if v in (false_label, "错误", "错", "否", "false", "False", "F", "f"):
            return {"answer": "false"}
        raise ToolError("判断题 answer 需为 true/false 或「正确」/「错误」")
    raise ToolError("判断题 answer 需为布尔值（true/false）")


def convert_question(raw: dict, survey_type: str) -> dict:
    """把 AI 友好的题目对象转换为后端 PUT /surveys/{id}/design 接受的题目结构。"""
    if not isinstance(raw, dict):
        raise ToolError("题目必须是 JSON 对象")
    qtype = str(raw.get("type") or "").strip()
    allowed = NORMAL_TYPES if survey_type == "normal" else EXAM_TYPES if survey_type == "exam" else []
    if qtype not in allowed:
        supported = "、".join(allowed) if allowed else "（网页类型不使用题目，请使用 create_webpage）"
        raise ToolError(f"{survey_type} 类型不支持题型「{qtype}」；支持：{supported}")

    cfg: dict[str, Any] = copy.deepcopy(raw.get("config")) if isinstance(raw.get("config"), dict) else {}
    base: dict[str, Any] = {
        "type": qtype,
        "title": str(raw.get("title") or ""),
        "description": str(raw.get("description") or ""),
        "required": bool(raw.get("required", False)),
        "is_hidden": bool(raw.get("is_hidden", False)),
        "config": cfg,
        "score": 0.0,
        "correct_answer": None,
        "analysis": "",
    }
    if raw.get("id") is not None:
        try:
            base["id"] = int(raw["id"])
        except (TypeError, ValueError):
            raise ToolError("题目 id 必须是整数（新建题目不要传 id）")

    correct_indices: list[int] = []
    if qtype in ("single_choice", "multi_choice", "dropdown", "ranking"):
        raw_opts = raw["options"] if "options" in raw else cfg.get("options")
        if raw_opts is None:
            raise ToolError(f"题型「{qtype}」需要提供 options 选项数组")
        options, correct_indices = _normalize_options(raw_opts)
        cfg["options"] = options
    elif qtype == "true_false":
        cfg["true_label"] = str(raw.get("true_label") or "正确")
        cfg["false_label"] = str(raw.get("false_label") or "错误")
        cfg.pop("options", None)
    elif qtype == "fill_blank":
        if survey_type == "exam":
            raw_blanks = raw["blanks"] if "blanks" in raw else cfg.get("blanks")
            if not isinstance(raw_blanks, list) or not raw_blanks:
                raise ToolError('考试填空题需要提供 blanks 数组，例如 [{"answer":"答案","score":10}]')
            blanks = []
            total_blank_score = 0.0
            for idx, b in enumerate(raw_blanks):
                if not isinstance(b, dict):
                    raise ToolError(f"blanks[{idx}] 必须是对象")
                match = b.get("match") or "exact"
                if match not in ("exact", "contains"):
                    raise ToolError(f"blanks[{idx}].match 只能是 exact 或 contains")
                try:
                    bscore = float(b.get("score") or 0)
                except (TypeError, ValueError):
                    raise ToolError(f"blanks[{idx}].score 必须是数字")
                if bscore < 0:
                    raise ToolError(f"blanks[{idx}].score 不能为负数")
                blanks.append(
                    {
                        "id": str(b.get("id") or _gen("b_")),
                        "placeholder": str(b.get("placeholder") or ""),
                        "answer": str(b.get("answer") or ""),
                        "match": match,
                        "ignore_case": bool(b.get("ignore_case", False)),
                        "score": bscore,
                    }
                )
                total_blank_score += bscore
            cfg["blanks"] = blanks
            if raw.get("score") is None:
                base["score"] = round(total_blank_score, 2)
        else:
            cfg.pop("blanks", None)
            if raw.get("max_length") is not None:
                cfg["max_length"] = int(raw["max_length"])
            if raw.get("placeholder") is not None:
                cfg["placeholder"] = str(raw["placeholder"])
    elif qtype in ("textarea", "text_input", "essay"):
        if raw.get("max_length") is not None:
            cfg["max_length"] = int(raw["max_length"])
        if raw.get("placeholder") is not None:
            cfg["placeholder"] = str(raw["placeholder"])
    elif qtype == "nps":
        if raw.get("min_label") is not None:
            cfg["min_label"] = str(raw["min_label"])
        if raw.get("max_label") is not None:
            cfg["max_label"] = str(raw["max_label"])
    elif qtype == "datetime":
        mode = raw.get("mode", cfg.get("mode", "date"))
        if mode not in ("date", "time", "datetime"):
            raise ToolError("datetime 的 mode 只能是 date、time 或 datetime")
        cfg["mode"] = mode
        for key in ("min", "max"):
            if raw.get(key) is not None:
                cfg[key] = str(raw[key])
    elif qtype == "matrix_fill":
        cfg["rows"] = _normalize_items(
            raw["rows"] if "rows" in raw else cfg.get("rows"), "r_", "rows"
        )
        cfg["columns"] = _normalize_items(
            raw["columns"] if "columns" in raw else cfg.get("columns"), "c_", "columns"
        )
    elif qtype in ("matrix_single", "matrix_multi"):
        cfg["rows"] = _normalize_items(
            raw["rows"] if "rows" in raw else cfg.get("rows"), "r_", "rows"
        )
        raw_opts = raw["options"] if "options" in raw else cfg.get("options")
        if raw_opts is None:
            raise ToolError(f"题型「{qtype}」需要提供 options 列选项数组")
        options, _ = _normalize_options(raw_opts)
        cfg["options"] = options
    elif qtype == "table_fill":
        cfg["rows"] = _normalize_items(
            raw["rows"] if "rows" in raw else cfg.get("rows"), "r_", "rows"
        )
        cfg["columns"] = _normalize_items(
            raw["columns"] if "columns" in raw else cfg.get("columns"), "c_", "columns"
        )
    elif qtype == "table_dropdown":
        rows = _normalize_items(raw["rows"] if "rows" in raw else cfg.get("rows"), "r_", "rows")
        raw_cols = raw["columns"] if "columns" in raw else cfg.get("columns")
        if not isinstance(raw_cols, list) or not raw_cols:
            raise ToolError("table_dropdown 需要提供 columns 数组，每列包含 label 与 options")
        cols = []
        for idx, c in enumerate(raw_cols):
            if not isinstance(c, dict):
                raise ToolError(f"columns[{idx}] 必须是对象")
            label = str(c.get("label") or "").strip()
            if not label:
                raise ToolError(f"columns[{idx}] 的 label 不能为空")
            copts, _ = _normalize_options(c.get("options"), f"columns[{idx}].options")
            cols.append(
                {
                    "id": str(c.get("id") or _gen("c_")),
                    "label": label,
                    "is_hidden": bool(c.get("is_hidden", False)),
                    "options": copts,
                }
            )
        cfg["rows"] = rows
        cfg["columns"] = cols
    elif qtype in ("page_break", "paragraph"):
        cfg = {}

    if survey_type == "exam":
        if qtype in EXAM_BASIC_TYPES:
            base["score"] = 0.0
            base["correct_answer"] = None
            base["analysis"] = ""
        else:
            if raw.get("score") is not None:
                try:
                    base["score"] = float(raw["score"])
                except (TypeError, ValueError):
                    raise ToolError("score 必须是数字")
            base["analysis"] = str(raw.get("analysis") or "")
            if qtype in ("single_choice", "multi_choice", "dropdown"):
                base["correct_answer"] = _resolve_choice_answer(
                    qtype, cfg["options"], correct_indices, raw
                )
            elif qtype == "true_false":
                base["correct_answer"] = _resolve_true_false_answer(raw, cfg)
            else:
                # fill_blank 标准答案在 config.blanks；essay 答案在 analysis
                base["correct_answer"] = None
    else:
        base["score"] = 0.0
        base["correct_answer"] = None
        base["analysis"] = ""
    return base


def convert_questions(questions: list[dict], survey_type: str) -> list[dict]:
    if not isinstance(questions, list):
        raise ToolError("questions 必须是题目对象数组")
    if not questions:
        raise ToolError("questions 不能为空；至少提供一道题目")
    return [convert_question(q, survey_type) for q in questions]


def parse_questions_jsonl(text: str) -> list[dict]:
    """解析 JSONL：每行一个题目对象，忽略空行和以 # 开头的注释行。"""
    if not isinstance(text, str):
        raise ToolError("questions_jsonl 必须是字符串")
    questions: list[dict] = []
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ToolError(f"JSONL 第 {line_number} 行不是合法 JSON：{exc.msg}") from exc
        if not isinstance(item, dict):
            raise ToolError(f"JSONL 第 {line_number} 行必须是 JSON 对象")
        questions.append(item)
    if not questions:
        raise ToolError("JSONL 中没有有效的题目")
    return questions


def resolve_questions(
    questions: list[dict] | None,
    questions_jsonl: str | None,
    *,
    required: bool = True,
) -> list[dict] | None:
    if questions is not None and questions_jsonl is not None:
        raise ToolError("questions 和 questions_jsonl 只能选一种，不要同时提供")
    if questions_jsonl is not None:
        return parse_questions_jsonl(questions_jsonl)
    if questions is not None:
        if not isinstance(questions, list):
            raise ToolError("questions 必须是题目对象数组")
        return questions
    if required:
        raise ToolError("请提供 questions（JSON 数组）或 questions_jsonl（JSONL 文本）")
    return None
