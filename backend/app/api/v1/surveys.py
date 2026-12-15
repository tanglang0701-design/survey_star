from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_owned_survey
from app.db.session import get_db
from app.models import Response, ResponseAnswer, Survey, SurveyPage, SurveyQuestion, User
from app.schemas import DesignSaveIn, PageIn, SurveyCreateIn, SurveyUpdateIn
from app.services.constants import (
    EXAM_BASIC_TYPES,
    MAX_HTML_BYTES,
    NON_ANSWERABLE_TYPES,
    SURVEY_TYPES,
    VALID_RESPONSE_STATUSES,
    default_settings,
)
from app.services.survey_service import (
    clone_config_and_answer,
    count_valid_responses,
    ensure_unique_slug,
    get_questions,
    get_used_item_ids,
    html_byte_size,
    num,
    regrade_after_settings_change,
    save_design,
    serialize_question,
    serialize_survey_summary,
    validate_for_publish,
    validate_page_html,
    validate_settings,
)

router = APIRouter(prefix="/surveys", tags=["surveys"])

DEFAULT_TITLES = {"normal": "未命名问卷", "exam": "未命名考试", "webpage": "未命名网页"}


async def survey_detail(db: AsyncSession, survey: Survey) -> dict:
    questions = await get_questions(db, survey.id)
    rc = await count_valid_responses(db, survey.id)
    has_resp = rc > 0
    data = serialize_survey_summary(survey, rc)
    data["questions"] = [serialize_question(q) for q in questions]
    data["has_responses"] = has_resp
    data["used_ids"] = sorted(await get_used_item_ids(db, survey.id)) if has_resp else []
    data["total_score"] = round(
        sum(
            num(q.score)
            for q in questions
            if q.type not in NON_ANSWERABLE_TYPES and q.type not in EXAM_BASIC_TYPES
        ),
        2,
    )
    return data


@router.get("")
async def list_surveys(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    keyword: str | None = None,
    type: str | None = None,
    status: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    filters = [Survey.user_id == user.id, Survey.deleted_at.is_(None)]
    if keyword and keyword.strip():
        filters.append(Survey.title.ilike(f"%{keyword.strip()}%"))
    if type:
        filters.append(Survey.type == type)
    if status:
        filters.append(Survey.status == status)

    total = int(await db.scalar(select(func.count()).select_from(Survey).where(*filters)) or 0)
    resp_count = (
        select(func.count(Response.id))
        .where(
            Response.survey_id == Survey.id,
            Response.status.in_(VALID_RESPONSE_STATUSES),
        )
        .correlate(Survey)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(Survey, resp_count.label("rc"))
        .where(*filters)
        .order_by(Survey.updated_at.desc(), Survey.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [serialize_survey_summary(s, int(rc or 0)) for s, rc in rows.all()]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("")
async def create_survey(
    payload: SurveyCreateIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.type not in SURVEY_TYPES:
        raise HTTPException(status_code=400, detail="不支持的问卷类型")
    title = (payload.title or "").strip() or DEFAULT_TITLES[payload.type]
    if len(title) > 200:
        raise HTTPException(status_code=400, detail="标题不能超过 200 个字符")
    survey = Survey(
        user_id=user.id,
        type=payload.type,
        title=title,
        description="",
        status="draft",
        slug=await ensure_unique_slug(db),
        settings=default_settings(payload.type),
    )
    db.add(survey)
    await db.commit()
    await db.refresh(survey)
    return await survey_detail(db, survey)


@router.get("/{survey_id}")
async def get_survey(
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    return await survey_detail(db, survey)


def _page_payload(page: SurveyPage | None) -> dict:
    html = page.html_content if page else ""
    return {
        "html": html,
        "char_count": len(html),
        "byte_size": html_byte_size(html),
        "max_bytes": MAX_HTML_BYTES,
        "updated_at": page.updated_at.isoformat() if page and page.updated_at else None,
    }


@router.get("/{survey_id}/page")
async def get_survey_page(
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    if survey.type != "webpage":
        raise HTTPException(status_code=400, detail="仅网页类型支持 HTML 内容")
    page = await db.get(SurveyPage, survey.id)
    return _page_payload(page)


@router.put("/{survey_id}/page")
async def save_survey_page(
    payload: PageIn,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    if survey.type != "webpage":
        raise HTTPException(status_code=400, detail="仅网页类型支持 HTML 内容")
    validate_page_html(payload.html)
    page = await db.get(SurveyPage, survey.id)
    now = datetime.now(timezone.utc)
    if page is None:
        page = SurveyPage(survey_id=survey.id, html_content=payload.html)
        db.add(page)
    else:
        page.html_content = payload.html
        page.updated_at = now
    survey.updated_at = now
    await db.commit()
    await db.refresh(page)
    return _page_payload(page)


@router.put("/{survey_id}")
async def update_survey(
    payload: SurveyUpdateIn,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    if payload.title is not None:
        title = payload.title.strip()
        if not title:
            raise HTTPException(status_code=400, detail="标题不能为空")
        if len(title) > 200:
            raise HTTPException(status_code=400, detail="标题不能超过 200 个字符")
        survey.title = title
    if payload.description is not None:
        survey.description = payload.description
    settings_changed = False
    if payload.settings is not None:
        new_settings = validate_settings(survey.type, payload.settings, survey.settings or {})
        settings_changed = new_settings != (survey.settings or {})
        survey.settings = new_settings
    survey.updated_at = datetime.now(timezone.utc)
    await db.flush()
    if settings_changed and survey.type == "exam":
        await regrade_after_settings_change(db, survey)
    await db.commit()
    await db.refresh(survey)
    return await survey_detail(db, survey)


@router.put("/{survey_id}/design")
async def save_survey_design(
    payload: DesignSaveIn,
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    await save_design(db, survey, payload.questions)
    survey.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(survey)
    return await survey_detail(db, survey)


@router.post("/{survey_id}/publish")
async def publish_survey(
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    questions = await get_questions(db, survey.id)
    page = await db.get(SurveyPage, survey.id) if survey.type == "webpage" else None
    validate_for_publish(survey, questions, page)
    now = datetime.now(timezone.utc)
    if survey.published_at is None:
        survey.published_at = now
    survey.closed_at = None
    survey.status = "published"
    survey.updated_at = now
    await db.commit()
    await db.refresh(survey)
    return await survey_detail(db, survey)


@router.post("/{survey_id}/close")
async def close_survey(
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    if survey.status != "published":
        raise HTTPException(status_code=400, detail="只有已发布的问卷才能关闭")
    now = datetime.now(timezone.utc)
    survey.status = "closed"
    survey.closed_at = now
    survey.updated_at = now
    await db.commit()
    await db.refresh(survey)
    return await survey_detail(db, survey)


@router.post("/{survey_id}/reopen")
async def reopen_survey(
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    if survey.status != "closed":
        raise HTTPException(status_code=400, detail="只有已关闭的问卷才能重新发布")
    questions = await get_questions(db, survey.id)
    page = await db.get(SurveyPage, survey.id) if survey.type == "webpage" else None
    validate_for_publish(survey, questions, page)
    survey.status = "published"
    survey.closed_at = None
    survey.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(survey)
    return await survey_detail(db, survey)


@router.post("/{survey_id}/duplicate")
async def duplicate_survey(
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    questions = await get_questions(db, survey.id)
    title = f"{survey.title}（副本）"
    if len(title) > 200:
        title = title[:200]
    new_survey = Survey(
        user_id=survey.user_id,
        type=survey.type,
        title=title,
        description=survey.description,
        status="draft",
        slug=await ensure_unique_slug(db),
        settings=dict(survey.settings or {}),
    )
    db.add(new_survey)
    await db.flush()
    for q in questions:
        cfg, ca = clone_config_and_answer(q.type, q.config, q.correct_answer)
        db.add(
            SurveyQuestion(
                survey_id=new_survey.id,
                type=q.type,
                title=q.title,
                description=q.description,
                required=q.required,
                is_hidden=q.is_hidden,
                position=q.position,
                config=cfg,
                score=q.score,
                correct_answer=ca,
                analysis=q.analysis,
            )
        )
    if survey.type == "webpage":
        page = await db.get(SurveyPage, survey.id)
        if page is not None and page.html_content:
            db.add(SurveyPage(survey_id=new_survey.id, html_content=page.html_content))
    await db.commit()
    await db.refresh(new_survey)
    return await survey_detail(db, new_survey)


@router.delete("/{survey_id}")
async def delete_survey(
    survey: Survey = Depends(get_owned_survey),
    db: AsyncSession = Depends(get_db),
):
    """删除问卷：始终允许（已有答卷时连同全部答卷、答案一并删除，不可恢复）。"""
    # 按外键依赖顺序显式清理：答卷答案 → 答卷 → 网页 HTML → 题目 → 问卷
    response_ids = list(await db.scalars(select(Response.id).where(Response.survey_id == survey.id)))
    if response_ids:
        await db.execute(delete(ResponseAnswer).where(ResponseAnswer.response_id.in_(response_ids)))
        await db.execute(delete(Response).where(Response.id.in_(response_ids)))
    await db.execute(delete(SurveyPage).where(SurveyPage.survey_id == survey.id))
    await db.execute(delete(SurveyQuestion).where(SurveyQuestion.survey_id == survey.id))
    await db.execute(delete(Survey).where(Survey.id == survey.id))
    await db.commit()
    return {"ok": True}
