"""报告数据集、原始答卷分页、文本答案分页（供 MCP 与 AI 报告使用）。"""
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Response, Survey, SurveyQuestion
from app.services.answer_format import format_answer
from app.services.constants import NON_ANSWERABLE_TYPES, VALID_RESPONSE_STATUSES
from app.services.cross_tab import compute_cross_tab
from app.services.stats import compute_stats
from app.services.survey_service import num, num_or_none

LISTABLE_RESPONSE_STATUSES = ("submitted", "grading", "graded", "expired")
TEXT_TYPES = {"fill_blank", "textarea", "text_input", "essay", "datetime"}


def has_value(v: Any) -> bool:
    if v is None:
        return False
    if isinstance(v, str):
        return bool(v.strip())
    if isinstance(v, (list, dict)):
        return len(v) > 0
    return True


def _sanitize_config(q: SurveyQuestion) -> dict:
    cfg = q.config or {}
    out: dict[str, Any] = {}

    def item(x: dict) -> dict:
        d = {"id": x.get("id"), "label": x.get("label", ""), "is_hidden": bool(x.get("is_hidden"))}
        return d

    if isinstance(cfg.get("options"), list):
        out["options"] = [item(o) for o in cfg["options"] if isinstance(o, dict)]
    if isinstance(cfg.get("rows"), list):
        out["rows"] = [item(r) for r in cfg["rows"] if isinstance(r, dict)]
    if isinstance(cfg.get("columns"), list):
        cols = []
        for c in cfg["columns"]:
            if not isinstance(c, dict):
                continue
            d = item(c)
            if isinstance(c.get("options"), list):
                d["options"] = [item(o) for o in c["options"] if isinstance(o, dict)]
            cols.append(d)
        out["columns"] = cols
    if isinstance(cfg.get("blanks"), list):
        out["blanks"] = [
            {"id": b.get("id"), "placeholder": b.get("placeholder", "")}
            for b in cfg["blanks"]
            if isinstance(b, dict)
        ]
    return out


def _question_meta(q: SurveyQuestion) -> dict:
    return {
        "id": q.id,
        "type": q.type,
        "title": q.title,
        "description": q.description,
        "required": bool(q.required),
        "is_hidden": bool(q.is_hidden),
        "score": num(q.score),
        "config": _sanitize_config(q),
    }


def _validate_status(status: str | None) -> list[str]:
    if status:
        if status not in LISTABLE_RESPONSE_STATUSES:
            raise HTTPException(status_code=400, detail="无效的状态筛选")
        return [status]
    return list(LISTABLE_RESPONSE_STATUSES)


async def _response_no_map(db: AsyncSession, survey_id: int) -> dict[int, int]:
    """返回 listable 答卷按提交时间正序的编号（从 1 开始，与导出的答卷编号一致）。"""
    ids = await db.scalars(
        select(Response.id)
        .where(
            Response.survey_id == survey_id,
            Response.status.in_(LISTABLE_RESPONSE_STATUSES),
        )
        .order_by(Response.submitted_at.asc().nullsfirst(), Response.id.asc())
    )
    return {rid: idx + 1 for idx, rid in enumerate(ids)}


async def list_raw_responses(
    db: AsyncSession,
    survey: Survey,
    questions: list[SurveyQuestion],
    page: int,
    page_size: int,
    status: str | None = None,
    anonymize: bool = True,
) -> dict:
    statuses = _validate_status(status)
    filters = [Response.survey_id == survey.id, Response.status.in_(statuses)]
    total = int(await db.scalar(select(func.count()).select_from(Response).where(*filters)) or 0)
    no_map = await _response_no_map(db, survey.id)

    rows = await db.scalars(
        select(Response)
        .where(*filters)
        .options(selectinload(Response.answers))
        .order_by(Response.submitted_at.desc().nullslast(), Response.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    qmap = {q.id: q for q in questions}
    items = []
    for r in rows:
        amap = {a.question_id: a for a in r.answers}
        answers = []
        for q in questions:
            if q.type in NON_ANSWERABLE_TYPES:
                continue
            a = amap.get(q.id)
            if a is None or not has_value(a.answer):
                continue
            answers.append(
                {
                    "question_id": q.id,
                    "value": a.answer,
                    "display": format_answer(q, a.answer),
                    "score": num_or_none(a.score),
                    "is_correct": a.is_correct,
                    "comment": a.comment,
                }
            )
        item: dict[str, Any] = {
            "no": no_map.get(r.id, 0),
            "status": r.status,
            "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
            "duration_seconds": r.duration_seconds,
            "objective_score": num_or_none(r.objective_score),
            "subjective_score": num_or_none(r.subjective_score),
            "total_score": num_or_none(r.total_score),
            "passed": r.passed,
            "answers": answers,
        }
        if not anonymize:
            item["id"] = r.id
        items.append(item)

    return {
        "items": items,
        "questions": [
            _question_meta(q) for q in questions if q.type not in NON_ANSWERABLE_TYPES
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


async def list_text_answers(
    db: AsyncSession,
    survey: Survey,
    question: SurveyQuestion,
    page: int,
    page_size: int,
    status: str | None = None,
) -> dict:
    if question.type not in TEXT_TYPES:
        raise HTTPException(
            status_code=400,
            detail="仅填空题、多行文本、单行文本、简答题和日期题支持文本答案分页",
        )
    statuses = _validate_status(status)
    no_map = await _response_no_map(db, survey.id)
    rows = await db.scalars(
        select(Response)
        .where(Response.survey_id == survey.id, Response.status.in_(statuses))
        .options(selectinload(Response.answers))
        .order_by(Response.submitted_at.desc().nullslast(), Response.id.desc())
    )
    all_items = []
    for r in rows:
        a = next((x for x in r.answers if x.question_id == question.id), None)
        if a is None or not has_value(a.answer):
            continue
        text = format_answer(question, a.answer)
        if not text.strip():
            continue
        item: dict[str, Any] = {
            "no": no_map.get(r.id, 0),
            "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
            "text": text,
            "score": num_or_none(a.score),
            "is_correct": a.is_correct,
            "comment": a.comment,
        }
        all_items.append(item)
    total = len(all_items)
    start = (page - 1) * page_size
    return {
        "survey_id": survey.id,
        "question": {"id": question.id, "type": question.type, "title": question.title},
        "items": all_items[start : start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def _evenly_sample(items: list[Any], limit: int) -> list[Any]:
    n = len(items)
    if n <= limit:
        return list(items)
    if limit <= 0:
        return []
    if limit == 1:
        return [items[0]]
    idxs = [int(i * n / limit) for i in range(limit)]
    # 保证索引唯一且在范围内
    out = []
    last = -1
    for idx in idxs:
        idx = min(max(idx, last + 1), n - 1)
        if idx > n - 1:
            break
        out.append(items[idx])
        last = idx
    return out


async def build_report_data(
    db: AsyncSession,
    survey: Survey,
    questions: list[SurveyQuestion],
    max_text_per_question: int,
    cross_pairs: list[tuple[int, int]],
) -> dict:
    qmap = {q.id: q for q in questions}
    for row_id, col_id in cross_pairs:
        if row_id not in qmap or col_id not in qmap:
            raise HTTPException(status_code=404, detail="交叉分析题目不存在")
    cross_tabs = []
    for row_id, col_id in cross_pairs:
        cross_tabs.append(
            await compute_cross_tab(db, survey, qmap[row_id], qmap[col_id])
        )

    stats = await compute_stats(db, survey, questions)

    response_rows = await db.scalars(
        select(Response)
        .where(
            Response.survey_id == survey.id,
            Response.status.in_(VALID_RESPONSE_STATUSES),
        )
        .options(selectinload(Response.answers))
        .order_by(Response.submitted_at.asc(), Response.id.asc())
    )
    responses = list(response_rows.unique().all())
    seq_map = {r.id: idx + 1 for idx, r in enumerate(responses)}

    text_samples = []
    for q in questions:
        if q.type not in TEXT_TYPES:
            continue
        raw_items = []
        for r in responses:
            a = next((x for x in r.answers if x.question_id == q.id), None)
            if a is None or not has_value(a.answer):
                continue
            text = format_answer(q, a.answer)
            if not text.strip():
                continue
            item: dict[str, Any] = {"no": seq_map.get(r.id, 0), "text": text}
            if survey.type == "exam" and q.type == "essay":
                item["score"] = num_or_none(a.score)
            raw_items.append(item)
        total = len(raw_items)
        sampled_items = _evenly_sample(raw_items, max_text_per_question)
        text_samples.append(
            {
                "question_id": q.id,
                "title": q.title,
                "type": q.type,
                "total": total,
                "sampled": len(sampled_items),
                "sampling": "full" if total <= max_text_per_question else "evenly_sampled",
                "items": sampled_items,
            }
        )

    multi_choice_exists = any(q.type == "multi_choice" for q in questions)
    hidden_exists = any(q.is_hidden for q in questions)
    notes = []
    if text_samples:
        notes.append(
            "stats 为频次分析汇总；text_samples 为文本答案抽样（见各项 total/sampled/sampling），不代表全部原文。"
        )
    if multi_choice_exists:
        notes.append("多选题各选项百分比分母为该题作答人数，百分比之和可能超过 100%。")
    if cross_tabs:
        notes.append("交叉分析仅统计同时作答两道题的答卷，详见各交叉表的 base 与 notes。")
    if survey.type == "exam":
        overview = stats.get("overview", {})
        if not overview.get("has_pass_line"):
            notes.append("本次考试未设置及格线，不统计及格率。")
        pending = int(overview.get("pending_grading") or 0)
        if pending > 0:
            notes.append(f"当前有 {pending} 份答卷待阅卷（主观题尚未评分），总分可能随后续阅卷变化。")
    if hidden_exists:
        notes.append("统计与数据中包含已隐藏题目的历史作答。")

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "survey": {
            "id": survey.id,
            "type": survey.type,
            "title": survey.title,
            "description": survey.description,
            "status": survey.status,
            "settings": survey.settings or {},
            "response_count": stats.get("overview", {}).get("response_count", len(responses)),
        },
        "questions": [
            {
                "id": q.id,
                "type": q.type,
                "title": q.title,
                "description": q.description,
                "is_hidden": bool(q.is_hidden),
                "score": num(q.score),
            }
            for q in questions
        ],
        "stats": stats,
        "cross_tabs": cross_tabs,
        "text_samples": text_samples,
        "meta": {
            "notes": notes,
            "text_sampling": {
                "strategy": "evenly_sampled",
                "max_per_question": max_text_per_question,
            },
            "valid_response_count": stats.get("overview", {}).get("response_count", len(responses)),
        },
    }
