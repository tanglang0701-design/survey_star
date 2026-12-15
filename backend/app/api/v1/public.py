import random
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models import Response, ResponseAnswer, Survey, SurveyPage, SurveyQuestion
from app.schemas import SubmitIn
from app.services.constants import EXAM_BASIC_TYPES
from app.services.grading import (
    clean_answer,
    grade_new_answer,
    is_blank,
    recompute_response,
)
from app.services.survey_service import get_questions, num

router = APIRouter(prefix="/public", tags=["public"])

SHUFFLE_OPTION_TYPES = {"single_choice", "multi_choice", "dropdown", "ranking"}
GRACE_SECONDS = 30


def _visible(items) -> list[dict]:
    return [it for it in (items or []) if isinstance(it, dict) and not it.get("is_hidden")]


def _simple_items(items) -> list[dict]:
    return [{"id": it["id"], "label": it.get("label", "")} for it in _visible(items)]


def public_config(q: SurveyQuestion) -> dict:
    config = q.config or {}
    t = q.type
    if t in ("single_choice", "multi_choice", "dropdown", "ranking", "true_false"):
        return {"options": _simple_items(config.get("options"))}
    if t in ("matrix_single", "matrix_multi"):
        return {"rows": _simple_items(config.get("rows")), "options": _simple_items(config.get("options"))}
    if t in ("matrix_fill", "table_fill"):
        return {"rows": _simple_items(config.get("rows")), "columns": _simple_items(config.get("columns"))}
    if t == "table_dropdown":
        return {
            "rows": _simple_items(config.get("rows")),
            "columns": [
                {
                    "id": c["id"],
                    "label": c.get("label", ""),
                    "options": _simple_items(c.get("options")),
                }
                for c in _visible(config.get("columns"))
            ],
        }
    if t == "fill_blank":
        if isinstance(config.get("blanks"), list):
            return {
                "blanks": [
                    {"id": b["id"], "placeholder": b.get("placeholder", "")}
                    for b in config.get("blanks") or []
                ]
            }
        return {
            "max_length": int(config.get("max_length") or 500),
            "placeholder": str(config.get("placeholder", "")),
        }
    if t == "textarea":
        return {
            "max_length": int(config.get("max_length") or 2000),
            "placeholder": str(config.get("placeholder", "")),
        }
    if t == "text_input":
        return {
            "max_length": int(config.get("max_length") or 200),
            "placeholder": str(config.get("placeholder", "")),
        }
    if t == "essay":
        return {
            "max_length": int(config.get("max_length") or 5000),
            "placeholder": str(config.get("placeholder", "")),
        }
    if t == "nps":
        return {
            "min_label": str(config.get("min_label", "完全不推荐")),
            "max_label": str(config.get("max_label", "非常推荐")),
        }
    if t == "datetime":
        return {
            "mode": config.get("mode") or "date",
            "min": str(config.get("min") or ""),
            "max": str(config.get("max") or ""),
        }
    if t == "heading":
        return {"level": int(config.get("level") or 2)}
    if t == "image":
        return {"url": str(config.get("url") or ""), "alt": str(config.get("alt") or "")}
    if t == "button":
        return {"url": str(config.get("url") or ""), "new_window": bool(config.get("new_window"))}
    return {}


def public_question(q: SurveyQuestion, snapshot: dict | None = None) -> dict:
    cfg = public_config(q)
    if snapshot and "options" in cfg and q.type in SHUFFLE_OPTION_TYPES:
        order = (snapshot.get("option_orders") or {}).get(str(q.id))
        if order:
            opt_map = {o["id"]: o for o in cfg["options"]}
            reordered = [opt_map[i] for i in order if i in opt_map]
            for o in cfg["options"]:
                if o not in reordered:
                    reordered.append(o)
            cfg["options"] = reordered
    return {
        "id": q.id,
        "type": q.type,
        "title": q.title,
        "description": q.description,
        "required": q.required,
        "score": num(q.score),
        "config": cfg,
    }


def _ordered_questions(questions: list[SurveyQuestion], snapshot: dict | None) -> list[SurveyQuestion]:
    if not snapshot:
        return list(questions)
    qmap = {q.id: q for q in questions}
    ordered = [qmap[i] for i in snapshot.get("question_order", []) if i in qmap]
    for q in questions:
        if q not in ordered:
            ordered.append(q)
    return ordered


async def _get_survey_by_slug(db: AsyncSession, slug: str) -> Survey:
    survey = await db.scalar(
        select(Survey).where(Survey.slug == slug, Survey.deleted_at.is_(None))
    )
    if survey is None:
        raise HTTPException(status_code=404, detail="问卷不存在或链接有误")
    return survey


def _check_published_for_view(survey: Survey) -> None:
    if survey.status == "draft":
        raise HTTPException(status_code=404, detail="问卷尚未发布")
    if survey.status == "closed":
        raise HTTPException(status_code=404, detail="问卷已关闭")


@router.get("/surveys/{slug}")
async def get_public_survey(slug: str, db: AsyncSession = Depends(get_db)):
    survey = await _get_survey_by_slug(db, slug)
    _check_published_for_view(survey)
    questions = await get_questions(db, survey.id)
    visible = [q for q in questions if not q.is_hidden]
    return {
        "slug": survey.slug,
        "type": survey.type,
        "title": survey.title,
        "description": survey.description,
        "settings": survey.settings or {},
        "questions": [public_question(q) for q in visible],
    }


@router.get("/surveys/{slug}/html")
async def get_public_survey_html(slug: str, db: AsyncSession = Depends(get_db)):
    """网页（展示型页面）类型：原样返回存储的完整 HTML 内容。"""
    survey = await _get_survey_by_slug(db, slug)
    _check_published_for_view(survey)
    if survey.type != "webpage":
        raise HTTPException(status_code=400, detail="该问卷不是网页类型")
    page = await db.get(SurveyPage, survey.id)
    html = (page.html_content if page else "") or ""
    if not html.strip():
        html = (
            '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            "<title>网页内容为空</title></head>"
            '<body style="font-family: sans-serif; text-align: center; padding: 80px 20px; color: #667085;">'
            "该网页暂无内容</body></html>"
        )
    return HTMLResponse(
        content=html,
        media_type="text/html; charset=utf-8",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/surveys/{slug}/attempts")
async def start_attempt(slug: str, request: Request, db: AsyncSession = Depends(get_db)):
    survey = await _get_survey_by_slug(db, slug)
    _check_published_for_view(survey)
    if survey.type != "exam":
        raise HTTPException(status_code=400, detail="仅考试类型需要开始作答")
    questions = [q for q in await get_questions(db, survey.id) if not q.is_hidden]
    settings = survey.settings or {}
    now = datetime.now(timezone.utc)
    duration = int(settings.get("duration_minutes") or 0)
    deadline = now + timedelta(minutes=duration) if duration > 0 else None

    rng = random.SystemRandom()
    q_ids = [q.id for q in questions]
    if settings.get("shuffle_questions"):
        rng.shuffle(q_ids)
    option_orders: dict[str, list[str]] = {}
    if settings.get("shuffle_options"):
        for q in questions:
            if q.type in SHUFFLE_OPTION_TYPES:
                opt_ids = [o["id"] for o in _visible((q.config or {}).get("options"))]
                rng.shuffle(opt_ids)
                option_orders[str(q.id)] = opt_ids
    snapshot = {"question_order": q_ids, "option_orders": option_orders}

    response = Response(
        survey_id=survey.id,
        token=secrets.token_urlsafe(24),
        status="in_progress",
        started_at=now,
        deadline_at=deadline,
        order_snapshot=snapshot,
        ip=(request.client.host if request.client else None),
        user_agent=(request.headers.get("user-agent") or "")[:500] or None,
    )
    db.add(response)
    await db.commit()
    await db.refresh(response)

    ordered = _ordered_questions(questions, snapshot)
    return {
        "token": response.token,
        "response_id": response.id,
        "started_at": response.started_at.isoformat(),
        "deadline_at": response.deadline_at.isoformat() if response.deadline_at else None,
        "server_now": datetime.now(timezone.utc).isoformat(),
        "settings": settings,
        "title": survey.title,
        "description": survey.description,
        "questions": [public_question(q, snapshot) for q in ordered],
    }


@router.post("/surveys/{slug}/submit")
async def submit_survey(slug: str, payload: SubmitIn, request: Request, db: AsyncSession = Depends(get_db)):
    survey = await _get_survey_by_slug(db, slug)
    if survey.status == "draft":
        raise HTTPException(status_code=404, detail="问卷尚未发布")
    if survey.status == "closed":
        raise HTTPException(status_code=400, detail="问卷已关闭，无法提交")
    if survey.type == "webpage":
        raise HTTPException(status_code=400, detail="展示型页面无需提交")

    questions = await get_questions(db, survey.id)
    all_map = {q.id: q for q in questions}
    visible = [q for q in questions if not q.is_hidden]
    visible_map = {q.id: q for q in visible}

    parsed: dict[int, object] = {}
    for raw_key, value in payload.answers.items():
        try:
            qid = int(raw_key)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="答案数据格式错误")
        if qid in all_map and all_map[qid].is_hidden:
            raise HTTPException(status_code=400, detail="包含已隐藏题目的答案，请刷新页面后重试")
        if qid not in visible_map:
            raise HTTPException(status_code=400, detail="包含无效题目的答案")
        parsed[qid] = value

    cleaned: dict[int, object] = {}
    skip_required = bool(payload.auto_submit) and survey.type == "exam"
    for q in visible:
        if q.type in ("page_break", "paragraph"):
            continue
        raw = parsed.get(q.id)
        try:
            val = clean_answer(q, raw)
        except ValueError as exc:
            name = (q.title or "").strip().replace("\n", " ")[:18]
            raise HTTPException(status_code=400, detail=f"「{name}」{exc}")
        if is_blank(val):
            if q.required and not skip_required:
                name = (q.title or "").strip().replace("\n", " ")[:18]
                raise HTTPException(status_code=400, detail=f"「{name}」为必答题")
            continue
        cleaned[q.id] = val

    now = datetime.now(timezone.utc)

    if survey.type == "normal":
        response = Response(
            survey_id=survey.id,
            token=secrets.token_urlsafe(24),
            status="submitted",
            started_at=now,
            submitted_at=now,
            duration_seconds=0,
            ip=(request.client.host if request.client else None),
            user_agent=(request.headers.get("user-agent") or "")[:500] or None,
        )
        db.add(response)
        await db.flush()
        for qid, val in cleaned.items():
            db.add(ResponseAnswer(response_id=response.id, question_id=qid, answer=val))
        await db.commit()
        return {
            "token": response.token,
            "response_id": response.id,
            "submitted": True,
            "submit_text": str((survey.settings or {}).get("submit_text") or "感谢您的参与！"),
        }

    # 考试提交
    if not payload.token:
        raise HTTPException(status_code=400, detail="缺少考试会话凭证，请重新开始考试")
    response = await db.scalar(
        select(Response).where(
            Response.token == payload.token,
            Response.survey_id == survey.id,
            Response.status == "in_progress",
        )
    )
    if response is None:
        raise HTTPException(status_code=400, detail="考试会话无效或已提交，请重新开始考试")
    if response.deadline_at is not None:
        if now > response.deadline_at + timedelta(seconds=GRACE_SECONDS):
            response.status = "expired"
            response.submitted_at = None
            await db.commit()
            raise HTTPException(status_code=400, detail="考试已超时，本次作答已失效")
        effective = min(now, response.deadline_at)
    else:
        effective = now
    response.submitted_at = effective
    response.duration_seconds = max(0, int((effective - response.started_at).total_seconds()))
    response.status = "graded"
    answers: list[ResponseAnswer] = []
    for qid, val in cleaned.items():
        q = visible_map[qid]
        ans = ResponseAnswer(response_id=response.id, question_id=qid, answer=val)
        grade_new_answer(q, ans)
        db.add(ans)
        answers.append(ans)
    await db.flush()
    recompute_response(response, answers, all_map, survey)
    await db.commit()
    return {
        "token": response.token,
        "response_id": response.id,
        "submitted": True,
        "status": response.status,
        "slug": survey.slug,
    }


@router.get("/responses/{token}/result")
async def get_result(token: str, db: AsyncSession = Depends(get_db)):
    response = await db.scalar(select(Response).where(Response.token == token))
    if response is None:
        raise HTTPException(status_code=404, detail="答卷不存在")
    survey = await db.get(Survey, response.survey_id)
    if survey is None or survey.deleted_at is not None:
        raise HTTPException(status_code=404, detail="问卷不存在")

    if survey.type == "normal":
        return {
            "type": "normal",
            "submitted": response.status == "submitted",
            "submit_text": str((survey.settings or {}).get("submit_text") or "感谢您的参与！"),
        }

    settings = survey.settings or {}
    show_score = bool(settings.get("show_score", True))
    show_answer = bool(settings.get("show_answer", True))
    pass_score = float(settings.get("pass_score") or 0)

    questions = await get_questions(db, survey.id)
    snapshot = response.order_snapshot or {}
    if snapshot.get("question_order"):
        qmap = {q.id: q for q in questions}
        ordered = [qmap[i] for i in snapshot.get("question_order", []) if i in qmap]
    else:
        ordered = [q for q in questions if not q.is_hidden]
    total_full = round(sum(num(q.score) for q in ordered), 2)

    ans_rows = await db.scalars(
        select(ResponseAnswer).where(ResponseAnswer.response_id == response.id)
    )
    amap = {a.question_id: a for a in ans_rows}

    status = response.status
    graded = status == "graded"
    pending = status == "grading"

    result_questions = []
    for q in ordered:
        ans = amap.get(q.id)
        is_basic = q.type in EXAM_BASIC_TYPES
        item: dict = {
            "id": q.id,
            "type": q.type,
            "title": q.title,
            "description": q.description,
            "required": q.required,
            "score": num(q.score),
            "config": public_config(q),
            "answer": ans.answer if ans else None,
            "basic_info": is_basic,
        }
        if show_score and not is_basic:
            if ans is not None and ans.score is not None:
                item["earned"] = float(ans.score)
            elif ans is not None and q.type == "essay":
                item["earned"] = None
            else:
                item["earned"] = 0.0 if status in ("graded", "grading") else None
        if show_answer and not is_basic:
            item["is_correct"] = ans.is_correct if ans else (False if q.type != "essay" and status in ("graded", "grading") else None)
            if q.type == "fill_blank" and isinstance((q.config or {}).get("blanks"), list):
                item["correct_answer"] = {
                    "blanks": [
                        {
                            "id": b["id"],
                            "answer": b.get("answer", ""),
                            "match": b.get("match", "exact"),
                            "ignore_case": bool(b.get("ignore_case")),
                            "score": float(b.get("score") or 0),
                        }
                        for b in (q.config or {}).get("blanks") or []
                    ]
                }
            else:
                item["correct_answer"] = q.correct_answer
            item["analysis"] = q.analysis or ""
        if show_score and ans is not None and ans.comment:
            item["comment"] = ans.comment
        result_questions.append(item)

    show_totals = show_score and status in ("graded", "grading")
    passed_value = response.passed if (graded and pass_score > 0) else None
    return {
        "type": "exam",
        "survey_title": survey.title,
        "slug": survey.slug,
        "status": status,
        "expired": status == "expired",
        "pending_grading": pending,
        "graded": graded,
        "show_score": show_score,
        "show_answer": show_answer,
        "total_full_score": total_full,
        "pass_score": pass_score,
        "total_score": float(response.total_score) if show_totals and response.total_score is not None else None,
        "objective_score": float(response.objective_score) if show_totals and response.objective_score is not None else None,
        "subjective_score": float(response.subjective_score) if show_totals and response.subjective_score is not None else None,
        "passed": passed_value,
        "submitted_at": response.submitted_at.isoformat() if response.submitted_at else None,
        "questions": result_questions,
    }
