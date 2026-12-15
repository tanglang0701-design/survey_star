import json
import secrets
import string
import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Response, ResponseAnswer, Survey, SurveyQuestion
from app.schemas import QuestionIn
from app.services.constants import (
    CHOICE_TYPES,
    EXAM_BASIC_TYPES,
    MATRIX_TYPES,
    MAX_HTML_BYTES,
    NON_ANSWERABLE_TYPES,
    QUESTION_TYPES_BY_SURVEY,
    SURVEY_TYPES,
    TABLE_TYPES,
    VALID_RESPONSE_STATUSES,
    default_settings,
)


def html_byte_size(html: str) -> int:
    return len((html or "").encode("utf-8"))


def validate_page_html(html: str) -> int:
    """校验网页类型 HTML 内容大小，返回字节数。"""
    size = html_byte_size(html)
    if size > MAX_HTML_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"HTML 内容超过 1.00 MB 上限（当前 {size / 1024:.1f} KB），请精简后再保存",
        )
    return size


def num(v: Any) -> float:
    return float(v) if v is not None else 0.0


def num_or_none(v: Any) -> float | None:
    return float(v) if v is not None else None


def gen_item_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:12]}"


def generate_slug() -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))


async def ensure_unique_slug(db: AsyncSession) -> str:
    for _ in range(20):
        slug = generate_slug()
        exists_slug = await db.scalar(select(exists().where(Survey.slug == slug)))
        if not exists_slug:
            return slug
    return secrets.token_hex(8)


def serialize_question(q: SurveyQuestion) -> dict:
    return {
        "id": q.id,
        "survey_id": q.survey_id,
        "type": q.type,
        "title": q.title,
        "description": q.description,
        "required": q.required,
        "is_hidden": q.is_hidden,
        "position": q.position,
        "config": q.config or {},
        "score": num(q.score),
        "correct_answer": q.correct_answer,
        "analysis": q.analysis or "",
    }


def serialize_survey_summary(s: Survey, response_count: int) -> dict:
    return {
        "id": s.id,
        "type": s.type,
        "title": s.title,
        "description": s.description,
        "status": s.status,
        "slug": s.slug,
        "settings": s.settings or {},
        "published_at": s.published_at.isoformat() if s.published_at else None,
        "closed_at": s.closed_at.isoformat() if s.closed_at else None,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "updated_at": s.updated_at.isoformat() if s.updated_at else None,
        "response_count": response_count,
    }


async def get_questions(db: AsyncSession, survey_id: int) -> list[SurveyQuestion]:
    result = await db.scalars(
        select(SurveyQuestion)
        .where(SurveyQuestion.survey_id == survey_id)
        .order_by(SurveyQuestion.position, SurveyQuestion.id)
    )
    return list(result)


async def count_valid_responses(db: AsyncSession, survey_id: int) -> int:
    from sqlalchemy import func

    return int(
        await db.scalar(
            select(func.count()).select_from(Response).where(
                Response.survey_id == survey_id,
                Response.status.in_(VALID_RESPONSE_STATUSES),
            )
        )
        or 0
    )


async def has_responses(db: AsyncSession, survey_id: int) -> bool:
    return bool(
        await db.scalar(
            select(
                exists().where(
                    Response.survey_id == survey_id,
                    Response.status.in_(VALID_RESPONSE_STATUSES),
                )
            )
        )
    )


def _collect_strings(obj: Any, out: set[str]) -> None:
    if isinstance(obj, str):
        out.add(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out.add(str(k))
            _collect_strings(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _collect_strings(v, out)


def collect_item_ids(config: dict) -> set[str]:
    ids: set[str] = set()
    if not isinstance(config, dict):
        return ids
    for key in ("options", "rows", "columns", "blanks"):
        items = config.get(key)
        if not isinstance(items, list):
            continue
        for it in items:
            if not isinstance(it, dict):
                continue
            if it.get("id"):
                ids.add(str(it["id"]))
            if key == "columns" and isinstance(it.get("options"), list):
                for op in it["options"]:
                    if isinstance(op, dict) and op.get("id"):
                        ids.add(str(op["id"]))
    return ids


async def get_used_item_ids(db: AsyncSession, survey_id: int) -> set[str]:
    rows = await db.scalars(
        select(ResponseAnswer.answer)
        .join(Response, Response.id == ResponseAnswer.response_id)
        .where(
            Response.survey_id == survey_id,
            Response.status.in_(VALID_RESPONSE_STATUSES),
        )
    )
    used: set[str] = set()
    for answer in rows:
        _collect_strings(answer, used)
    return used


def _normalize_items(items: Any, prefix: str) -> list[dict]:
    result: list[dict] = []
    if not isinstance(items, list):
        return result
    for it in items:
        if not isinstance(it, dict):
            continue
        result.append(
            {
                "id": str(it.get("id") or gen_item_id(prefix)),
                "label": str(it.get("label", "")),
                "is_hidden": bool(it.get("is_hidden", False)),
            }
        )
    return result


def normalize_config(qtype: str, raw_config: Any) -> dict:
    config = json.loads(json.dumps(raw_config or {}))
    if not isinstance(config, dict):
        config = {}

    if qtype in ("single_choice", "multi_choice", "dropdown", "ranking"):
        config["options"] = _normalize_items(config.get("options"), "o_")
        if not config["options"]:
            config["options"] = [
                {"id": gen_item_id("o_"), "label": "选项1", "is_hidden": False},
                {"id": gen_item_id("o_"), "label": "选项2", "is_hidden": False},
            ]
    elif qtype == "true_false":
        config["options"] = [
            {"id": "true", "label": str(config.get("true_label") or "正确"), "is_hidden": False},
            {"id": "false", "label": str(config.get("false_label") or "错误"), "is_hidden": False},
        ]
        config.pop("true_label", None)
        config.pop("false_label", None)
    elif qtype == "fill_blank":
        if "blanks" in config and isinstance(config.get("blanks"), list):
            blanks = []
            for i, b in enumerate(config["blanks"]):
                if not isinstance(b, dict):
                    continue
                blanks.append(
                    {
                        "id": str(b.get("id") or gen_item_id("b_")),
                        "placeholder": str(b.get("placeholder", "")),
                        "answer": str(b.get("answer", "") or ""),
                        "match": b.get("match") if b.get("match") in ("exact", "contains") else "exact",
                        "ignore_case": bool(b.get("ignore_case", False)),
                        "score": float(b.get("score") or 0),
                    }
                )
            config["blanks"] = blanks
        else:
            config["max_length"] = int(config.get("max_length") or 500)
            config["placeholder"] = str(config.get("placeholder", ""))
    elif qtype == "textarea":
        config["max_length"] = int(config.get("max_length") or 2000)
        config["placeholder"] = str(config.get("placeholder", ""))
    elif qtype == "text_input":
        config["max_length"] = int(config.get("max_length") or 200)
        config["placeholder"] = str(config.get("placeholder", ""))
    elif qtype == "essay":
        config["max_length"] = int(config.get("max_length") or 5000)
        config["placeholder"] = str(config.get("placeholder", ""))
    elif qtype == "nps":
        config["min_label"] = str(config.get("min_label", "完全不推荐"))
        config["max_label"] = str(config.get("max_label", "非常推荐"))
    elif qtype == "datetime":
        config["mode"] = config.get("mode") if config.get("mode") in ("date", "time", "datetime") else "date"
        config["min"] = str(config.get("min", "") or "")
        config["max"] = str(config.get("max", "") or "")
    elif qtype == "matrix_fill":
        config["rows"] = _normalize_items(config.get("rows"), "r_")
        config["columns"] = _normalize_items(config.get("columns"), "c_")
    elif qtype in ("matrix_single", "matrix_multi"):
        config["rows"] = _normalize_items(config.get("rows"), "r_")
        config["options"] = _normalize_items(config.get("options"), "c_")
    elif qtype == "table_fill":
        config["rows"] = _normalize_items(config.get("rows"), "r_")
        config["columns"] = _normalize_items(config.get("columns"), "c_")
    elif qtype == "table_dropdown":
        config["rows"] = _normalize_items(config.get("rows"), "r_")
        columns = []
        raw_columns = config.get("columns") if isinstance(config.get("columns"), list) else []
        for raw_col in raw_columns:
            if not isinstance(raw_col, dict):
                continue
            columns.append(
                {
                    "id": str(raw_col.get("id") or gen_item_id("c_")),
                    "label": str(raw_col.get("label", "")),
                    "is_hidden": bool(raw_col.get("is_hidden", False)),
                    "options": _normalize_items(raw_col.get("options"), "o_"),
                }
            )
        config["columns"] = columns
    elif qtype == "heading":
        level = config.get("level")
        config["level"] = int(level) if level in (1, 2, 3, "1", "2", "3") else 2
    elif qtype == "image":
        config["url"] = str(config.get("url", "") or "")
        config["alt"] = str(config.get("alt", "") or "")
    elif qtype == "button":
        config["url"] = str(config.get("url", "") or "")
        config["new_window"] = bool(config.get("new_window", False))
    elif qtype in ("page_break", "paragraph", "richtext", "divider"):
        config = {}
    return config


def _validate_question_config(qtype: str, title: str, config: dict, is_exam: bool, score: float, correct_answer: dict | None) -> None:
    def fail(msg: str) -> None:
        raise HTTPException(status_code=400, detail=msg)

    name = title.strip() if title else qtype
    label = f"题目「{name[:20]}」" if title else f"题目({qtype})"

    if qtype in NON_ANSWERABLE_TYPES:
        if qtype == "heading" and not title.strip():
            fail("标题区块内容不能为空")
        if qtype == "image" and not config.get("url"):
            fail("图片区块需要填写图片地址")
        if qtype == "button":
            if not title.strip():
                fail("按钮区块需要填写按钮文案")
            if not config.get("url"):
                fail("按钮区块需要填写跳转链接")
        if qtype == "richtext" and not title.strip():
            fail("富文本区块内容不能为空")
        return

    if not title.strip():
        fail(f"{label}的题干不能为空")

    if qtype in CHOICE_TYPES or qtype == "true_false":
        options = config.get("options") or []
        visible = [o for o in options if not o.get("is_hidden")]
        min_count = 1 if qtype == "ranking" else 2
        if len(visible) < min_count:
            fail(f"{label}至少需要 {min_count} 个可见选项")
        if any(not str(o.get("label", "")).strip() for o in visible):
            fail(f"{label}存在空选项文案")
    elif qtype == "matrix_fill":
        rows = [r for r in config.get("rows") or [] if not r.get("is_hidden")]
        cols = [c for c in config.get("columns") or [] if not c.get("is_hidden")]
        if not rows or not cols:
            fail(f"{label}需要至少一行和一列")
        if any(not str(r.get("label", "")).strip() for r in rows) or any(
            not str(c.get("label", "")).strip() for c in cols
        ):
            fail(f"{label}存在空的行/列文案")
    elif qtype in ("matrix_single", "matrix_multi"):
        rows = [r for r in config.get("rows") or [] if not r.get("is_hidden")]
        opts = [o for o in config.get("options") or [] if not o.get("is_hidden")]
        if not rows or not opts:
            fail(f"{label}需要至少一行和一列选项")
        if any(not str(r.get("label", "")).strip() for r in rows) or any(
            not str(o.get("label", "")).strip() for o in opts
        ):
            fail(f"{label}存在空的行/选项文案")
    elif qtype == "table_fill":
        rows = [r for r in config.get("rows") or [] if not r.get("is_hidden")]
        cols = [c for c in config.get("columns") or [] if not c.get("is_hidden")]
        if not rows or not cols:
            fail(f"{label}需要至少一行和一列")
        if any(not str(r.get("label", "")).strip() for r in rows) or any(
            not str(c.get("label", "")).strip() for c in cols
        ):
            fail(f"{label}存在空的行/列表头")
    elif qtype == "table_dropdown":
        rows = [r for r in config.get("rows") or [] if not r.get("is_hidden")]
        cols = [c for c in config.get("columns") or [] if not c.get("is_hidden")]
        if not rows or not cols:
            fail(f"{label}需要至少一行和一列")
        for c in cols:
            if not str(c.get("label", "")).strip():
                fail(f"{label}存在空的列表头")
            if not [o for o in c.get("options") or [] if not o.get("is_hidden")]:
                fail(f"{label}的列「{c.get('label')}」至少需要一个下拉选项")

    if not is_exam:
        return

    # 基础信息题（不计分、无正确答案）
    if qtype in EXAM_BASIC_TYPES:
        return

    if score <= 0:
        fail(f"{label}需要设置大于 0 的分值")

    ca = correct_answer or {}
    if qtype in ("single_choice", "true_false"):
        ans = ca.get("answer")
        visible_ids = {o["id"] for o in config.get("options") or [] if not o.get("is_hidden")}
        if ans not in visible_ids:
            fail(f"{label}需要设置正确答案")
    elif qtype == "multi_choice":
        ans = ca.get("answer")
        visible_ids = {o["id"] for o in config.get("options") or [] if not o.get("is_hidden")}
        if not isinstance(ans, list) or not ans or any(a not in visible_ids for a in ans):
            fail(f"{label}需要设置正确答案（至少一个选项）")
    elif qtype == "fill_blank":
        blanks = config.get("blanks") or []
        if not blanks:
            fail(f"{label}至少需要一个填空")
        total_blank_score = 0.0
        for b in blanks:
            if not str(b.get("answer", "")).strip():
                fail(f"{label}存在未设置标准答案的填空")
            total_blank_score += float(b.get("score") or 0)
        if abs(total_blank_score - score) > 0.01:
            fail(f"{label}各空分值之和（{total_blank_score:g}）应等于题目分值（{score:g}）")
    elif qtype == "essay":
        pass


def validate_for_publish(survey: Survey, questions: list[SurveyQuestion], page: Any = None) -> None:
    is_exam = survey.type == "exam"
    if survey.type == "webpage":
        html = getattr(page, "html_content", None) if page is not None else ""
        if not html or not html.strip():
            raise HTTPException(status_code=400, detail="网页 HTML 内容不能为空，请先在 HTML 编辑器中编写并保存内容")
        validate_page_html(html)
        return

    if not questions:
        raise HTTPException(status_code=400, detail="问卷内容为空，无法发布")

    answerable = [q for q in questions if q.type not in NON_ANSWERABLE_TYPES]
    if not answerable:
        raise HTTPException(status_code=400, detail="至少需要一道可作答的题目才能发布")

    total_score = 0.0
    for q in questions:
        _validate_question_config(
            q.type, q.title, q.config or {}, is_exam, num(q.score), q.correct_answer
        )
        if is_exam and q.type not in NON_ANSWERABLE_TYPES and q.type not in EXAM_BASIC_TYPES:
            total_score += num(q.score)

    # 不再强制要求设置及格线（最低分数）：pass_score 为 0 或留空表示不设及格线，
    # 设置时也不限制必须小于等于试卷总分。


def validate_settings(survey_type: str, raw: dict | None, current: dict | None = None) -> dict:
    base = default_settings(survey_type)
    base.update(current or {})
    if raw is not None:
        base.update(raw)
    if survey_type == "normal":
        return {"submit_text": str(base.get("submit_text") or "感谢您的参与！")}
    if survey_type == "exam":
        def to_bool(v: Any) -> bool:
            return bool(v)

        try:
            duration = int(base.get("duration_minutes") or 0)
            pass_score = float(base.get("pass_score") or 0)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="考试设置参数格式错误")
        if duration < 0 or duration > 600:
            raise HTTPException(status_code=400, detail="考试时长应在 0–600 分钟之间")
        if pass_score < 0:
            raise HTTPException(status_code=400, detail="及格线不能为负数")
        # pass_score == 0 表示不设置及格线（不要求最低分数）
        return {
            "duration_minutes": duration,
            "pass_score": pass_score,
            "shuffle_questions": to_bool(base.get("shuffle_questions")),
            "shuffle_options": to_bool(base.get("shuffle_options")),
            "show_score": to_bool(base.get("show_score")),
            "show_answer": to_bool(base.get("show_answer")),
        }
    return {}


async def save_design(db: AsyncSession, survey: Survey, questions_in: list[QuestionIn]) -> None:
    if survey.type == "webpage":
        raise HTTPException(status_code=400, detail="网页类型请使用 HTML 编辑器保存页面内容")
    existing = await get_questions(db, survey.id)
    existing_map = {q.id: q for q in existing}
    has_resp = await has_responses(db, survey.id)
    used_ids = await get_used_item_ids(db, survey.id) if has_resp else set()
    allowed = set(QUESTION_TYPES_BY_SURVEY[survey.type])

    incoming_ids = [q.id for q in questions_in if q.id is not None]
    if len(incoming_ids) != len(set(incoming_ids)):
        raise HTTPException(status_code=400, detail="题目 ID 重复")
    unknown_ids = [i for i in incoming_ids if i not in existing_map]
    if unknown_ids:
        raise HTTPException(status_code=400, detail="存在无效的题目 ID")

    if has_resp:
        missing = set(existing_map) - set(incoming_ids)
        if missing:
            raise HTTPException(
                status_code=400,
                detail="已有答卷的问卷不能删除题目，只能将题目设置为隐藏",
            )

    for qin in questions_in:
        if qin.type not in allowed:
            raise HTTPException(status_code=400, detail=f"当前问卷类型不支持题型：{qin.type}")
        old = existing_map.get(qin.id) if qin.id else None
        new_config = normalize_config(qin.type, qin.config)
        if has_resp and old is not None:
            if old.type != qin.type:
                raise HTTPException(
                    status_code=400,
                    detail="已有答卷的问卷不能修改题目类型，只能隐藏或新增题目",
                )
            old_item_ids = collect_item_ids(old.config or {})
            new_item_ids = collect_item_ids(new_config)
            removed = old_item_ids - new_item_ids
            locked = removed & used_ids
            if locked:
                raise HTTPException(
                    status_code=400,
                    detail="已被作答的选项/行列不能删除，只能设置为隐藏",
                )

    seen: set[int] = set()
    final_questions: list[SurveyQuestion] = []
    for idx, qin in enumerate(questions_in):
        config = normalize_config(qin.type, qin.config)
        is_exam = survey.type == "exam"
        is_basic = is_exam and qin.type in EXAM_BASIC_TYPES
        score = 0.0 if is_basic else (float(qin.score) if is_exam else 0.0)
        if score < 0:
            score = 0.0
        correct_answer = None if (not is_exam or is_basic) else qin.correct_answer
        analysis = "" if (not is_exam or is_basic) else qin.analysis
        q = existing_map.get(qin.id) if qin.id else None
        if q is None:
            q = SurveyQuestion(survey_id=survey.id, type=qin.type)
            db.add(q)
        else:
            seen.add(q.id)
        q.type = qin.type
        q.title = qin.title or ""
        q.description = qin.description or ""
        q.required = bool(qin.required) and qin.type not in NON_ANSWERABLE_TYPES
        q.is_hidden = bool(qin.is_hidden)
        q.position = idx
        q.config = config
        q.score = score
        q.correct_answer = correct_answer
        q.analysis = analysis or ""
        final_questions.append(q)

    for old_id, old_q in existing_map.items():
        if old_id not in seen:
            await db.delete(old_q)

    await db.flush()
    if survey.type == "exam" and has_resp:
        from app.services.grading import regrade_survey

        await regrade_survey(db, survey)
    await db.flush()


async def regrade_after_settings_change(db: AsyncSession, survey: Survey) -> None:
    if survey.type != "exam":
        return
    from app.services.grading import regrade_survey

    await regrade_survey(db, survey)


def clone_config_and_answer(qtype: str, config: dict | None, correct_answer: dict | None) -> tuple[dict, dict | None]:
    """复制题目配置时重新生成选项/行列 ID，并同步重映射正确答案中的选项引用。"""
    cfg = json.loads(json.dumps(config or {}))
    mapping: dict[str, str] = {}

    def regen(items: Any, prefix: str, keep_ids: bool = False) -> list[dict]:
        out: list[dict] = []
        for it in items or []:
            if not isinstance(it, dict):
                continue
            new = json.loads(json.dumps(it))
            if not keep_ids:
                old_id = it.get("id")
                new_id = gen_item_id(prefix)
                new["id"] = new_id
                if old_id:
                    mapping[str(old_id)] = new_id
            out.append(new)
        return out

    keep = qtype == "true_false"
    if qtype in ("single_choice", "multi_choice", "dropdown", "ranking", "matrix_single", "matrix_multi"):
        cfg["options"] = regen(cfg.get("options"), "o_", keep)
    if "rows" in cfg and qtype in MATRIX_TYPES | TABLE_TYPES:
        cfg["rows"] = regen(cfg.get("rows"), "r_")
    if "columns" in cfg and qtype in MATRIX_TYPES | TABLE_TYPES:
        new_cols = regen(cfg.get("columns"), "c_")
        if qtype == "table_dropdown":
            raw_cols = cfg.get("columns") or []
            for i, col in enumerate(new_cols):
                raw_col = raw_cols[i] if i < len(raw_cols) else {}
                col["options"] = regen(raw_col.get("options"), "o_")
        cfg["columns"] = new_cols

    ca = json.loads(json.dumps(correct_answer)) if correct_answer else None
    if ca and "answer" in ca and not keep:
        ans = ca["answer"]
        if isinstance(ans, list):
            ca["answer"] = [mapping.get(str(x), x) for x in ans]
        elif isinstance(ans, str):
            ca["answer"] = mapping.get(ans, ans)
    return cfg, ca
