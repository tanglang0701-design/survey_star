from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Response, ResponseAnswer, Survey, SurveyQuestion
from app.services.constants import NON_ANSWERABLE_TYPES, VALID_RESPONSE_STATUSES
from app.services.survey_service import get_questions, num

AUTO_GRADE_TYPES = {"single_choice", "multi_choice", "true_false", "fill_blank"}
EXAM_TYPES = {"single_choice", "multi_choice", "true_false", "fill_blank", "essay"}


def _visible(items: list[dict] | None) -> list[dict]:
    return [it for it in (items or []) if isinstance(it, dict) and not it.get("is_hidden")]


def _parse_dt(mode: str, value: str) -> str | None:
    value = value.strip()
    try:
        if mode == "date":
            return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d")
        if mode == "time":
            for fmt in ("%H:%M", "%H:%M:%S"):
                try:
                    return datetime.strptime(value, fmt).strftime("%H:%M")
                except ValueError:
                    continue
            return None
        for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(value, fmt).strftime("%Y-%m-%dT%H:%M")
            except ValueError:
                continue
        return None
    except ValueError:
        return None


def clean_answer(question: SurveyQuestion, raw: Any) -> Any:
    """校验并清洗单个题目的作答内容，非法时抛出 ValueError。"""
    qtype = question.type
    config = question.config or {}
    if qtype in NON_ANSWERABLE_TYPES:
        return None

    if qtype in ("single_choice", "dropdown", "true_false"):
        if raw is None or raw == "":
            return None
        if not isinstance(raw, str):
            raise ValueError("答案格式错误")
        ids = {o["id"] for o in _visible(config.get("options"))}
        if raw not in ids:
            raise ValueError("包含无效的选项")
        return raw

    if qtype == "multi_choice":
        if raw is None or raw == []:
            return None
        if not isinstance(raw, list) or any(not isinstance(x, str) for x in raw):
            raise ValueError("答案格式错误")
        ids = {o["id"] for o in _visible(config.get("options"))}
        if any(x not in ids for x in raw):
            raise ValueError("包含无效的选项")
        # 去重并保持顺序
        return list(dict.fromkeys(raw))

    if qtype == "ranking":
        if raw is None or raw == []:
            return None
        if not isinstance(raw, list) or any(not isinstance(x, str) for x in raw):
            raise ValueError("答案格式错误")
        ids = [o["id"] for o in _visible(config.get("options"))]
        if len(raw) != len(ids) or set(raw) != set(ids):
            raise ValueError("请完成全部选项的排序")
        return raw

    if qtype == "text_input":
        if raw is None:
            return None
        if not isinstance(raw, str):
            raise ValueError("答案格式错误")
        val = raw.strip()
        if not val:
            return None
        max_len = int(config.get("max_length") or 200)
        if len(val) > max_len:
            raise ValueError(f"内容长度不能超过 {max_len} 个字符")
        return val

    if qtype in ("fill_blank", "textarea", "essay"):
        if qtype == "fill_blank" and isinstance(config.get("blanks"), list):
            # 考试填空题：{blank_id: text}
            if raw is None or raw == {}:
                return None
            if not isinstance(raw, dict):
                raise ValueError("答案格式错误")
            blanks = config.get("blanks") or []
            cleaned: dict[str, str] = {}
            for b in blanks:
                val = raw.get(b["id"], "")
                if val is None:
                    val = ""
                if not isinstance(val, str):
                    raise ValueError("答案格式错误")
                val = val.strip()
                if len(val) > 500:
                    raise ValueError("单个填空内容过长")
                if val:
                    cleaned[b["id"]] = val
            return cleaned or None
        if raw is None:
            return None
        if not isinstance(raw, str):
            raise ValueError("答案格式错误")
        val = raw.strip() if qtype == "fill_blank" else raw
        if not val.strip():
            return None
        max_len = int(config.get("max_length") or (500 if qtype == "fill_blank" else 5000))
        if len(val) > max_len:
            raise ValueError(f"内容长度不能超过 {max_len} 个字符")
        return val

    if qtype == "nps":
        if raw is None or raw == "":
            return None
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError("答案格式错误")
        val = int(raw)
        if val != raw or val < 0 or val > 10:
            raise ValueError("NPS 评分需在 0–10 之间")
        return val

    if qtype == "datetime":
        if raw is None or raw == "":
            return None
        if not isinstance(raw, str):
            raise ValueError("答案格式错误")
        norm = _parse_dt(str(config.get("mode") or "date"), raw)
        if norm is None:
            raise ValueError("日期时间格式不正确")
        lo = config.get("min") or ""
        hi = config.get("max") or ""
        if lo:
            lo_n = _parse_dt(str(config.get("mode") or "date"), str(lo))
            if lo_n and norm < lo_n:
                raise ValueError("所选日期时间早于允许范围")
        if hi:
            hi_n = _parse_dt(str(config.get("mode") or "date"), str(hi))
            if hi_n and norm > hi_n:
                raise ValueError("所选日期时间晚于允许范围")
        return norm

    if qtype in ("matrix_fill", "table_fill"):
        if raw is None or raw == {}:
            return None
        if not isinstance(raw, dict):
            raise ValueError("答案格式错误")
        rows = {r["id"] for r in _visible(config.get("rows"))}
        cols = {c["id"] for c in _visible(config.get("columns"))}
        cleaned: dict[str, dict[str, str]] = {}
        for rid, row_val in raw.items():
            if rid not in rows or not isinstance(row_val, dict):
                continue
            row_out: dict[str, str] = {}
            for cid, cell in row_val.items():
                if cid not in cols or cell is None:
                    continue
                if not isinstance(cell, str):
                    raise ValueError("答案格式错误")
                text = cell.strip()
                if len(text) > 500:
                    raise ValueError("单元格内容过长")
                if text:
                    row_out[cid] = text
            if row_out:
                cleaned[rid] = row_out
        return cleaned or None

    if qtype in ("matrix_single", "matrix_multi"):
        if raw is None or raw == {}:
            return None
        if not isinstance(raw, dict):
            raise ValueError("答案格式错误")
        rows = {r["id"] for r in _visible(config.get("rows"))}
        opt_ids = {o["id"] for o in _visible(config.get("options"))}
        if qtype == "matrix_single":
            cleaned = {}
            for rid, val in raw.items():
                if rid not in rows or val in (None, ""):
                    continue
                if not isinstance(val, str) or val not in opt_ids:
                    raise ValueError("包含无效的选项")
                cleaned[rid] = val
            return cleaned or None
        cleaned_multi: dict[str, list[str]] = {}
        for rid, val in raw.items():
            if rid not in rows or val in (None, []):
                continue
            if not isinstance(val, list) or any(not isinstance(x, str) or x not in opt_ids for x in val):
                raise ValueError("包含无效的选项")
            uniq = list(dict.fromkeys(val))
            if uniq:
                cleaned_multi[rid] = uniq
        return cleaned_multi or None

    if qtype == "table_dropdown":
        if raw is None or raw == {}:
            return None
        if not isinstance(raw, dict):
            raise ValueError("答案格式错误")
        rows = {r["id"] for r in _visible(config.get("rows"))}
        cols = {c["id"]: c for c in _visible(config.get("columns"))}
        cleaned_td: dict[str, dict[str, str]] = {}
        for rid, row_val in raw.items():
            if rid not in rows or not isinstance(row_val, dict):
                continue
            row_out: dict[str, str] = {}
            for cid, val in row_val.items():
                if cid not in cols or val in (None, ""):
                    continue
                opt_ids = {o["id"] for o in _visible(cols[cid].get("options"))}
                if not isinstance(val, str) or val not in opt_ids:
                    raise ValueError("包含无效的选项")
                row_out[cid] = val
            if row_out:
                cleaned_td[rid] = row_out
        return cleaned_td or None

    # 未知题型：按原样返回
    return raw


def is_blank(cleaned: Any) -> bool:
    if cleaned is None:
        return True
    if isinstance(cleaned, str):
        return not cleaned.strip()
    if isinstance(cleaned, (list, dict)):
        return len(cleaned) == 0
    return False


def _match_blank(user_val: str, blank: dict) -> bool:
    user_val = (user_val or "").strip()
    answer = str(blank.get("answer", "") or "").strip()
    if not answer:
        return False
    if blank.get("ignore_case"):
        user_cmp, answer_cmp = user_val.lower(), answer.lower()
    else:
        user_cmp, answer_cmp = user_val, answer
    mode = blank.get("match") or "exact"
    if mode == "contains":
        return answer_cmp in user_cmp
    return user_cmp == answer_cmp


def grade_answer(question: SurveyQuestion, answer: Any) -> tuple[float, bool]:
    """对考试客观题/自动判分题判分，返回 (得分, 是否答对)。"""
    qtype = question.type
    full_score = num(question.score)
    ca = question.correct_answer or {}

    if qtype in ("single_choice", "true_false"):
        correct = answer is not None and answer == ca.get("answer")
        return (full_score if correct else 0.0, correct)

    if qtype == "multi_choice":
        correct_opts = set(ca.get("answer") or [])
        student = set(answer or []) if isinstance(answer, list) else set()
        correct = bool(correct_opts) and student == correct_opts
        return (full_score if correct else 0.0, correct)

    if qtype == "fill_blank":
        blanks = (question.config or {}).get("blanks") or []
        if not blanks:
            return 0.0, False
        user_map = answer if isinstance(answer, dict) else {}
        score = 0.0
        all_correct = True
        for b in blanks:
            matched = _match_blank(str(user_map.get(b["id"], "") or ""), b)
            if matched:
                score += float(b.get("score") or 0)
            else:
                all_correct = False
        return round(score, 2), all_correct

    return 0.0, False


def recompute_response(
    response: Response,
    answers: list[ResponseAnswer],
    questions_map: dict[int, SurveyQuestion],
    survey: Survey,
) -> None:
    if survey.type != "exam":
        return
    objective = 0.0
    subjective = 0.0
    pending = False
    for a in answers:
        q = questions_map.get(a.question_id)
        if not q:
            continue
        if q.type == "essay":
            if a.graded_at is None:
                pending = True
            subjective += float(a.score or 0)
        elif q.type in AUTO_GRADE_TYPES:
            objective += float(a.score or 0)
    response.objective_score = round(objective, 2)
    response.subjective_score = round(subjective, 2)
    response.total_score = round(objective + subjective, 2)
    pass_score = float((survey.settings or {}).get("pass_score") or 0)
    # 未设置及格线（pass_score <= 0）时不判定是否及格
    response.passed = (response.total_score >= pass_score - 1e-6) if pass_score > 0 else None
    if response.status in ("submitted", "grading", "graded"):
        response.status = "grading" if pending else "graded"


def grade_new_answer(question: SurveyQuestion, answer: ResponseAnswer) -> None:
    if question.type in AUTO_GRADE_TYPES:
        score, correct = grade_answer(question, answer.answer)
        answer.score = score
        answer.is_correct = correct
    elif question.type == "essay":
        answer.score = None
        answer.is_correct = None


async def regrade_survey(db: AsyncSession, survey: Survey) -> None:
    """按当前题目配置（分值、正确答案、及格线）重算已有考试答卷得分。"""
    if survey.type != "exam":
        return
    questions = await get_questions(db, survey.id)
    qmap = {q.id: q for q in questions}
    result = await db.scalars(
        select(Response)
        .where(
            Response.survey_id == survey.id,
            Response.status.in_(VALID_RESPONSE_STATUSES),
        )
        .options(selectinload(Response.answers))
    )
    for response in result.unique().all():
        answers = list(response.answers)
        for a in answers:
            q = qmap.get(a.question_id)
            if not q:
                continue
            if q.type in AUTO_GRADE_TYPES:
                score, correct = grade_answer(q, a.answer)
                a.score = score
                a.is_correct = correct
        recompute_response(response, answers, qmap, survey)
    await db.flush()
