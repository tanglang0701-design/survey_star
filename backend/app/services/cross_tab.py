"""两题交叉分析（仅支持选择题类型）。"""
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Response, Survey, SurveyQuestion
from app.services.constants import VALID_RESPONSE_STATUSES

CROSS_TAB_TYPES = {"single_choice", "multi_choice", "dropdown", "true_false"}


def _pct(part: float, total: float) -> float:
    return round(part / total * 100, 1) if total else 0.0


def validate_cross_question(q: SurveyQuestion, role: str = "题目") -> None:
    if q.type not in CROSS_TAB_TYPES:
        label = (q.title or "").strip()[:20] or q.type
        raise HTTPException(
            status_code=400,
            detail=f"{role}「{label}」不支持交叉分析，仅支持单选、多选、下拉和判断题",
        )


def _options(q: SurveyQuestion) -> list[dict]:
    return [o for o in (q.config or {}).get("options") or [] if isinstance(o, dict) and o.get("id")]


def _selected_ids(q: SurveyQuestion, answer: Any, valid_ids: set[str]) -> set[str]:
    if answer is None:
        return set()
    if q.type == "multi_choice":
        if isinstance(answer, list):
            return {x for x in answer if isinstance(x, str) and x in valid_ids}
        return set()
    if isinstance(answer, str) and answer in valid_ids:
        return {answer}
    return set()


async def compute_cross_tab(
    db: AsyncSession,
    survey: Survey,
    row_q: SurveyQuestion,
    col_q: SurveyQuestion,
) -> dict:
    validate_cross_question(row_q, "行题")
    validate_cross_question(col_q, "列题")
    if row_q.id == col_q.id:
        raise HTTPException(status_code=400, detail="交叉分析需要选择两道不同的题目")

    result = await db.scalars(
        select(Response)
        .where(
            Response.survey_id == survey.id,
            Response.status.in_(VALID_RESPONSE_STATUSES),
        )
        .options(selectinload(Response.answers))
    )
    responses = list(result.unique().all())

    row_opts = _options(row_q)
    col_opts = _options(col_q)
    row_valid = {str(o["id"]) for o in row_opts}
    col_valid = {str(o["id"]) for o in col_opts}

    counts: dict[tuple[str, str], int] = {}
    row_totals: dict[str, int] = {str(o["id"]): 0 for o in row_opts}
    col_totals: dict[str, int] = {str(o["id"]): 0 for o in col_opts}
    base = 0

    for r in responses:
        amap = {a.question_id: a.answer for a in r.answers}
        rset = _selected_ids(row_q, amap.get(row_q.id), row_valid)
        cset = _selected_ids(col_q, amap.get(col_q.id), col_valid)
        if not rset or not cset:
            continue
        base += 1
        for rid in rset:
            row_totals[rid] += 1
        for cid in cset:
            col_totals[cid] += 1
        for rid in rset:
            for cid in cset:
                counts[(rid, cid)] = counts.get((rid, cid), 0) + 1

    rows = []
    for ro in row_opts:
        rid = str(ro["id"])
        cells = []
        for co in col_opts:
            cid = str(co["id"])
            cnt = counts.get((rid, cid), 0)
            cells.append(
                {
                    "option_id": cid,
                    "label": co.get("label", ""),
                    "count": cnt,
                    "row_percent": _pct(cnt, row_totals.get(rid, 0)),
                    "col_percent": _pct(cnt, col_totals.get(cid, 0)),
                }
            )
        rows.append(
            {
                "option_id": rid,
                "label": ro.get("label", ""),
                "is_hidden": bool(ro.get("is_hidden")),
                "row_total": row_totals.get(rid, 0),
                "cells": cells,
            }
        )

    notes = [
        f"仅统计同时作答两道题的有效答卷（{base} 份；全部有效答卷 {len(responses)} 份）。"
    ]
    if row_q.type == "multi_choice" or col_q.type == "multi_choice":
        notes.append(
            "多选题按每个选中选项分别计数，各格之和可能大于样本量，百分比可能超过 100%。"
        )
    if row_q.is_hidden or col_q.is_hidden:
        notes.append("包含已隐藏题目的历史作答数据。")

    return {
        "survey_id": survey.id,
        "row_question": {
            "id": row_q.id,
            "title": row_q.title,
            "type": row_q.type,
            "is_hidden": bool(row_q.is_hidden),
        },
        "col_question": {
            "id": col_q.id,
            "title": col_q.title,
            "type": col_q.type,
            "is_hidden": bool(col_q.is_hidden),
        },
        "base": base,
        "total_responses": len(responses),
        "rows": rows,
        "notes": notes,
    }
