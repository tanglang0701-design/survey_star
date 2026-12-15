from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response as FastAPIResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_owned_survey
from app.core.config import settings
from app.core.security import ALGORITHM
from app.db.session import get_db
from app.models import Survey, SurveyQuestion, User
from app.schemas import ExportLinkIn
from app.services.cross_tab import compute_cross_tab
from app.services.export import build_export
from app.services.report_service import (
    LISTABLE_RESPONSE_STATUSES,
    build_report_data,
    list_raw_responses,
    list_text_answers,
)
from app.services.survey_service import get_questions

router = APIRouter()


def _make_export_token(survey_id: int, user_id: int, fmt: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "typ": "export",
        "sid": survey_id,
        "uid": user_id,
        "fmt": fmt,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


@router.post("/surveys/{survey_id}/export-links")
async def create_export_link(
    payload: ExportLinkIn,
    request: Request,
    survey: Survey = Depends(get_owned_survey),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    fmt = (payload.format or "xlsx").lower()
    if fmt not in ("xlsx", "csv"):
        raise HTTPException(status_code=400, detail="仅支持导出 xlsx 或 csv 格式")
    token = _make_export_token(survey.id, user.id, fmt)
    base = (settings.public_base_url or str(request.base_url)).rstrip("/")
    base_name = (survey.title or "问卷").replace("/", "_").replace("\\", "_").strip() or "问卷"
    return {
        "download_url": f"{base}/api/v1/public/exports/{token}",
        "filename": f"{base_name}-答卷.{fmt}",
        "format": fmt,
        "expires_at": (
            datetime.now(timezone.utc) + timedelta(minutes=5)
        ).isoformat(),
    }


@router.get("/public/exports/{token}")
async def download_export(token: str, db: AsyncSession = Depends(get_db)):
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=400, detail="下载链接无效或已过期")
    if payload.get("typ") != "export":
        raise HTTPException(status_code=400, detail="下载链接无效或已过期")
    try:
        survey_id = int(payload.get("sid"))
        user_id = int(payload.get("uid"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="下载链接无效或已过期")
    fmt = str(payload.get("fmt") or "xlsx")
    if fmt not in ("xlsx", "csv"):
        raise HTTPException(status_code=400, detail="下载链接无效或已过期")
    survey = await db.get(Survey, survey_id)
    if survey is None or survey.deleted_at is not None or survey.user_id != user_id:
        raise HTTPException(status_code=404, detail="下载链接无效或已过期")
    questions = await get_questions(db, survey.id)
    data, media_type, filename = await build_export(db, survey, questions, fmt)
    return FastAPIResponse(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@router.get("/surveys/{survey_id}/cross-tab")
async def cross_tab(
    row_question_id: int = Query(...),
    col_question_id: int = Query(...),
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    questions = await get_questions(db, survey.id)
    qmap = {q.id: q for q in questions}
    row_q = qmap.get(row_question_id)
    col_q = qmap.get(col_question_id)
    if row_q is None or col_q is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    return await compute_cross_tab(db, survey, row_q, col_q)


@router.get("/surveys/{survey_id}/responses/raw")
async def raw_responses(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = None,
    anonymize: bool = True,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    if status and status not in LISTABLE_RESPONSE_STATUSES:
        raise HTTPException(status_code=400, detail="无效的状态筛选")
    questions = await get_questions(db, survey.id)
    return await list_raw_responses(db, survey, questions, page, page_size, status, anonymize)


@router.get("/surveys/{survey_id}/questions/{question_id}/answers")
async def question_text_answers(
    question_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    status: str | None = None,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    if status and status not in LISTABLE_RESPONSE_STATUSES:
        raise HTTPException(status_code=400, detail="无效的状态筛选")
    question = await db.get(SurveyQuestion, question_id)
    if question is None or question.survey_id != survey.id:
        raise HTTPException(status_code=404, detail="题目不存在")
    return await list_text_answers(db, survey, question, page, page_size, status)


def _parse_cross_pairs(raw: str | None) -> list[tuple[int, int]]:
    if not raw or not raw.strip():
        return []
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if len(parts) > 10:
        raise HTTPException(status_code=400, detail="cross_tabs 最多支持 10 对题目")
    pairs: list[tuple[int, int]] = []
    for p in parts:
        seg = p.split(":")
        if len(seg) != 2:
            raise HTTPException(
                status_code=400,
                detail="cross_tabs 格式应为「行题ID:列题ID」，多对用英文逗号分隔",
            )
        try:
            pairs.append((int(seg[0].strip()), int(seg[1].strip())))
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="cross_tabs 中的题目 ID 必须为整数",
            )
    return pairs


@router.get("/surveys/{survey_id}/report-data")
async def report_data(
    max_text_per_question: int = Query(50, ge=1, le=200),
    cross_tabs: str | None = None,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    pairs = _parse_cross_pairs(cross_tabs)
    questions = await get_questions(db, survey.id)
    return await build_report_data(db, survey, questions, max_text_per_question, pairs)
