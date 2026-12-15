"""答案的可读文本格式化（导出、原始答卷、文本答案与报告数据集共用）。"""
from typing import Any

from app.models import SurveyQuestion


def format_answer(q: SurveyQuestion, answer: Any) -> str:
    qtype = q.type
    config = q.config or {}
    if answer is None:
        return ""
    if qtype in ("single_choice", "dropdown", "true_false"):
        labels = {o["id"]: o.get("label", "") for o in config.get("options") or []}
        return str(labels.get(answer, answer))
    if qtype == "multi_choice":
        labels = {o["id"]: o.get("label", "") for o in config.get("options") or []}
        if isinstance(answer, list):
            return "、".join(str(labels.get(x, x)) for x in answer)
        return str(answer)
    if qtype == "ranking":
        labels = {o["id"]: o.get("label", "") for o in config.get("options") or []}
        if isinstance(answer, list):
            return " > ".join(str(labels.get(x, x)) for x in answer)
        return str(answer)
    if qtype == "fill_blank" and isinstance(config.get("blanks"), list):
        if isinstance(answer, dict):
            parts = []
            for i, b in enumerate(config.get("blanks") or []):
                parts.append(f"空{i + 1}：{answer.get(b['id'], '')}")
            return "；".join(parts)
        return str(answer)
    if qtype in ("fill_blank", "textarea", "essay", "datetime", "text_input"):
        return str(answer)
    if qtype == "nps":
        return str(answer)
    if qtype in ("matrix_fill", "table_fill"):
        if not isinstance(answer, dict):
            return ""
        row_labels = {r["id"]: r.get("label", "") for r in config.get("rows") or []}
        col_labels = {c["id"]: c.get("label", "") for c in config.get("columns") or []}
        parts = []
        for rid, row_val in answer.items():
            if not isinstance(row_val, dict):
                continue
            for cid, cell in row_val.items():
                if cell:
                    parts.append(f"{row_labels.get(rid, rid)}-{col_labels.get(cid, cid)}：{cell}")
        return "；".join(parts)
    if qtype in ("matrix_single", "matrix_multi"):
        if not isinstance(answer, dict):
            return ""
        row_labels = {r["id"]: r.get("label", "") for r in config.get("rows") or []}
        opt_labels = {o["id"]: o.get("label", "") for o in config.get("options") or []}
        parts = []
        for rid, val in answer.items():
            if qtype == "matrix_single":
                parts.append(f"{row_labels.get(rid, rid)}：{opt_labels.get(val, val)}")
            elif isinstance(val, list):
                parts.append(
                    f"{row_labels.get(rid, rid)}："
                    + "、".join(str(opt_labels.get(x, x)) for x in val)
                )
        return "；".join(parts)
    if qtype == "table_dropdown":
        if not isinstance(answer, dict):
            return ""
        row_labels = {r["id"]: r.get("label", "") for r in config.get("rows") or []}
        col_map = {c["id"]: c for c in config.get("columns") or []}
        parts = []
        for rid, row_val in answer.items():
            if not isinstance(row_val, dict):
                continue
            for cid, val in row_val.items():
                col = col_map.get(cid, {})
                opt_labels = {o["id"]: o.get("label", "") for o in col.get("options") or []}
                parts.append(
                    f"{row_labels.get(rid, rid)}-{col.get('label', cid)}：{opt_labels.get(val, val)}"
                )
        return "；".join(parts)
    return str(answer)
