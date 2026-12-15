from datetime import datetime, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response as FastAPIResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_owned_survey
from app.api.v1.surveys import survey_detail
from app.db.session import get_db
from app.models import Response, ResponseAnswer, Survey
from app.schemas import GradeIn
from app.services.export import build_export
from app.services.grading import recompute_response
from app.services.stats import compute_stats
from app.services.survey_service import (
    get_questions,
    num,
    num_or_none,
    serialize_question,
)

router = APIRouter(prefix="/surveys", tags=["stats"])

LISTABLE_STATUSES = ("submitted", "grading", "graded", "expired")


def _response_summary(r: Response, no: int) -> dict:
    return {
        "no": no,
        "id": r.id,
        "status": r.status,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
        "duration_seconds": r.duration_seconds,
        "objective_score": num_or_none(r.objective_score),
        "subjective_score": num_or_none(r.subjective_score),
        "total_score": num_or_none(r.total_score),
        "passed": r.passed,
    }


async def _response_detail(db: AsyncSession, survey: Survey, response: Response) -> dict:
    questions = await get_questions(db, survey.id)
    ans_rows = await db.scalars(
        select(ResponseAnswer)
        .where(ResponseAnswer.response_id == response.id)
        .order_by(ResponseAnswer.id)
    )
    answers = list(ans_rows)
    base = {
        "id": response.id,
        "survey_id": response.survey_id,
        "status": response.status,
        "started_at": response.started_at.isoformat() if response.started_at else None,
        "submitted_at": response.submitted_at.isoformat() if response.submitted_at else None,
        "duration_seconds": response.duration_seconds,
        "objective_score": num_or_none(response.objective_score),
        "subjective_score": num_or_none(response.subjective_score),
        "total_score": num_or_none(response.total_score),
        "passed": response.passed,
    }
    return {
        **base,
        "survey": {
            "id": survey.id,
            "type": survey.type,
            "title": survey.title,
            "slug": survey.slug,
            "settings": survey.settings or {},
        },
        "questions": [serialize_question(q) for q in questions],
        "answers": [
            {
                "id": a.id,
                "question_id": a.question_id,
                "answer": a.answer,
                "score": num_or_none(a.score),
                "is_correct": a.is_correct,
                "comment": a.comment,
                "graded_at": a.graded_at.isoformat() if a.graded_at else None,
            }
            for a in answers
        ],
    }


@router.get("/{survey_id}/stats")
async def survey_stats(
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    questions = await get_questions(db, survey.id)
    return await compute_stats(db, survey, questions)


@router.get("/{survey_id}/responses")
async def list_responses(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: str | None = None,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    filters = [Response.survey_id == survey.id, Response.status.in_(LISTABLE_STATUSES)]
    if status:
        if status not in LISTABLE_STATUSES:
            raise HTTPException(status_code=400, detail="无效的状态筛选")
        filters.append(Response.status == status)
    total = int(await db.scalar(select(func.count()).select_from(Response).where(*filters)) or 0)
    rows = await db.scalars(
        select(Response)
        .where(*filters)
        .order_by(Response.submitted_at.desc().nullslast(), Response.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    offset = (page - 1) * page_size
    items = [_response_summary(r, offset + idx + 1) for idx, r in enumerate(rows)]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{survey_id}/responses/{response_id}")
async def get_response_detail(
    response_id: int,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    response = await db.get(Response, response_id)
    if response is None or response.survey_id != survey.id:
        raise HTTPException(status_code=404, detail="答卷不存在")
    return await _response_detail(db, survey, response)


@router.post("/{survey_id}/responses/{response_id}/grade")
async def grade_response(
    response_id: int,
    payload: GradeIn,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    if survey.type != "exam":
        raise HTTPException(status_code=400, detail="仅考试类型支持阅卷")
    response = await db.scalar(
        select(Response)
        .where(Response.id == response_id, Response.survey_id == survey.id)
        .options(selectinload(Response.answers))
    )
    if response is None:
        raise HTTPException(status_code=404, detail="答卷不存在")
    if response.status not in ("submitted", "grading", "graded"):
        raise HTTPException(status_code=400, detail="该答卷当前状态不可阅卷")

    questions = await get_questions(db, survey.id)
    qmap = {q.id: q for q in questions}
    answers = list(response.answers)
    amap = {a.question_id: a for a in answers}
    now = datetime.now(timezone.utc)

    for item in payload.grades:
        ans = amap.get(item.question_id)
        q = qmap.get(item.question_id)
        if q is None or q.type != "essay":
            raise HTTPException(status_code=400, detail="仅支持对主观简答题阅卷")
        if ans is None:
            raise HTTPException(status_code=400, detail="该主观题没有作答记录")
        max_score = num(q.score)
        score = float(item.score)
        if score < 0 or score > max_score + 0.001:
            raise HTTPException(status_code=400, detail=f"主观题得分应在 0 到 {max_score:g} 之间")
        ans.score = round(score, 2)
        ans.comment = (item.comment or "").strip() or None
        ans.graded_at = now
        ans.updated_at = now

    response.updated_at = now
    recompute_response(response, answers, qmap, survey)
    await db.commit()
    await db.refresh(response)
    return await _response_detail(db, survey, response)


@router.delete("/{survey_id}/responses/{response_id}")
async def delete_response(
    response_id: int,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    response = await db.get(Response, response_id)
    if response is None or response.survey_id != survey.id:
        raise HTTPException(status_code=404, detail="答卷不存在")
    await db.delete(response)
    await db.commit()
    return {"ok": True}


@router.get("/{survey_id}/export")
async def export_responses(
    format: str = Query("xlsx"),
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    fmt = format.lower()
    if fmt not in ("xlsx", "csv"):
        raise HTTPException(status_code=400, detail="仅支持导出 xlsx 或 csv 格式")
    questions = await get_questions(db, survey.id)
    data, media_type, filename = await build_export(db, survey, questions, fmt)
    return FastAPIResponse(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
