from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Response, Survey, SurveyQuestion
from app.services.constants import NON_ANSWERABLE_TYPES, VALID_RESPONSE_STATUSES
from app.services.grading import _match_blank
from app.services.survey_service import num

TEXT_LIMIT = 200


def _pct(part: float, total: float) -> float:
    return round(part / total * 100, 1) if total else 0.0


def _has_value(v: Any) -> bool:
    if v is None:
        return True if False else False
    if isinstance(v, str):
        return bool(v.strip())
    if isinstance(v, (list, dict)):
        return len(v) > 0
    return True


async def compute_stats(db: AsyncSession, survey: Survey, questions: list[SurveyQuestion]) -> dict:
    result = await db.scalars(
        select(Response)
        .where(
            Response.survey_id == survey.id,
            Response.status.in_(VALID_RESPONSE_STATUSES),
        )
        .options(selectinload(Response.answers))
        .order_by(Response.submitted_at.asc(), Response.id.asc())
    )
    responses = list(result.unique().all())

    overview: dict[str, Any] = {
        "response_count": len(responses),
        "last_submitted_at": (
            max((r.submitted_at for r in responses if r.submitted_at), default=None).isoformat()
            if any(r.submitted_at for r in responses)
            else None
        ),
    }

    if survey.type == "exam":
        from app.services.constants import EXAM_BASIC_TYPES

        total_full = sum(
            num(q.score)
            for q in questions
            if q.type not in NON_ANSWERABLE_TYPES and q.type not in EXAM_BASIC_TYPES
        )
        scores = [float(r.total_score or 0) for r in responses]
        avg = round(sum(scores) / len(scores), 2) if scores else 0.0
        pass_score_cfg = float((survey.settings or {}).get("pass_score") or 0)
        has_pass_line = pass_score_cfg > 0
        passed_count = sum(1 for r in responses if r.passed) if has_pass_line else 0
        buckets = [
            {"label": "0-59%", "count": 0},
            {"label": "60-69%", "count": 0},
            {"label": "70-79%", "count": 0},
            {"label": "80-89%", "count": 0},
            {"label": "90-100%", "count": 0},
        ]
        for s in scores:
            p = (s / total_full * 100) if total_full else 0
            if p < 60:
                buckets[0]["count"] += 1
            elif p < 70:
                buckets[1]["count"] += 1
            elif p < 80:
                buckets[2]["count"] += 1
            elif p < 90:
                buckets[3]["count"] += 1
            else:
                buckets[4]["count"] += 1
        overview.update(
            {
                "total_full_score": round(total_full, 2),
                "avg_score": avg,
                "max_score": max(scores) if scores else 0,
                "min_score": min(scores) if scores else 0,
                "passed_count": passed_count,
                "has_pass_line": has_pass_line,
                "pass_rate": _pct(passed_count, len(responses)) if has_pass_line else None,
                "pending_grading": sum(1 for r in responses if r.status == "grading"),
                "score_distribution": buckets,
            }
        )

    response_answers: list[dict[int, Any]] = []
    for r in responses:
        response_answers.append({a.question_id: a.answer for a in r.answers})

    question_stats: list[dict] = []
    for q in questions:
        if q.type in NON_ANSWERABLE_TYPES:
            continue
        config = q.config or {}
        answers = [m.get(q.id) for m in response_answers]
        valid_answers = [a for a in answers if _has_value(a)]
        answered_count = len(valid_answers)
        item: dict[str, Any] = {
            "id": q.id,
            "type": q.type,
            "title": q.title,
            "description": q.description,
            "is_hidden": q.is_hidden,
            "required": q.required,
            "score": num(q.score),
            "answered_count": answered_count,
            "total_count": len(responses),
        }

        if q.type in ("single_choice", "dropdown", "true_false"):
            counter = Counter(a for a in valid_answers if isinstance(a, str))
            options = [
                {
                    "id": o["id"],
                    "label": o.get("label", ""),
                    "is_hidden": bool(o.get("is_hidden")),
                    "count": counter.get(o["id"], 0),
                    "percent": _pct(counter.get(o["id"], 0), answered_count),
                }
                for o in config.get("options") or []
            ]
            item["options"] = options
            if q.type == "true_false" or survey.type == "exam":
                correct = (q.correct_answer or {}).get("answer")
                if correct is not None:
                    item["correct_count"] = counter.get(correct, 0) if isinstance(correct, str) else sum(
                        counter.get(c, 0) for c in (correct if isinstance(correct, list) else [])
                    )
                    item["correct_rate"] = _pct(item["correct_count"], answered_count)

        elif q.type == "multi_choice":
            counter = Counter()
            for a in valid_answers:
                if isinstance(a, list):
                    for x in set(a):
                        counter[x] += 1
            options = [
                {
                    "id": o["id"],
                    "label": o.get("label", ""),
                    "is_hidden": bool(o.get("is_hidden")),
                    "count": counter.get(o["id"], 0),
                    "percent": _pct(counter.get(o["id"], 0), answered_count),
                }
                for o in config.get("options") or []
            ]
            item["options"] = options
            if survey.type == "exam":
                correct_list = (q.correct_answer or {}).get("answer") or []
                correct_set = set(correct_list)
                if correct_set:
                    full_correct = sum(
                        1
                        for a in valid_answers
                        if isinstance(a, list) and set(a) == correct_set
                    )
                    item["correct_count"] = full_correct
                    item["correct_rate"] = _pct(full_correct, answered_count)

        elif q.type == "ranking":
            options = []
            for o in config.get("options") or []:
                ranks = []
                first = 0
                for a in valid_answers:
                    if isinstance(a, list) and o["id"] in a:
                        rank = a.index(o["id"]) + 1
                        ranks.append(rank)
                        if rank == 1:
                            first += 1
                options.append(
                    {
                        "id": o["id"],
                        "label": o.get("label", ""),
                        "is_hidden": bool(o.get("is_hidden")),
                        "avg_rank": round(sum(ranks) / len(ranks), 2) if ranks else None,
                        "first_count": first,
                        "first_rate": _pct(first, len(ranks)),
                    }
                )
            item["options"] = options

        elif q.type == "nps":
            dist = [0] * 11
            for a in valid_answers:
                if isinstance(a, (int, float)) and 0 <= int(a) <= 10:
                    dist[int(a)] += 1
            promoters = sum(dist[9:11])
            neutrals = dist[7] + dist[8]
            detractors = sum(dist[0:7])
            item["distribution"] = [{"score": i, "count": dist[i]} for i in range(11)]
            item["promoters"] = promoters
            item["neutrals"] = neutrals
            item["detractors"] = detractors
            item["promoter_rate"] = _pct(promoters, answered_count)
            item["detractor_rate"] = _pct(detractors, answered_count)
            item["nps_score"] = (
                round((promoters - detractors) / answered_count * 100, 1) if answered_count else 0.0
            )

        elif q.type == "fill_blank" and isinstance(config.get("blanks"), list):
            blanks = config.get("blanks") or []
            blank_stats = []
            for b in blanks:
                answered = 0
                correct = 0
                for a in valid_answers:
                    if isinstance(a, dict):
                        text = str(a.get(b["id"], "") or "").strip()
                        if text:
                            answered += 1
                            if _match_blank(text, b):
                                correct += 1
                blank_stats.append(
                    {
                        "id": b["id"],
                        "placeholder": b.get("placeholder", ""),
                        "answered_count": answered,
                        "correct_count": correct,
                        "correct_rate": _pct(correct, answered),
                    }
                )
            item["blanks"] = blank_stats
            texts = []
            for idx, a in enumerate(answers):
                if not _has_value(a):
                    continue
                if isinstance(a, dict):
                    joined = " | ".join(
                        str(a.get(b["id"], "") or "") for b in blanks
                    ).strip(" |")
                    texts.append({"no": idx + 1, "text": joined})
            item["texts"] = texts[-TEXT_LIMIT:]
            item["texts_total"] = len(texts)

        elif q.type in ("fill_blank", "textarea", "essay", "text_input"):
            texts = []
            for idx, a in enumerate(answers):
                if _has_value(a) and isinstance(a, str):
                    texts.append({"no": idx + 1, "text": a})
            item["texts"] = texts[-TEXT_LIMIT:]
            item["texts_total"] = len(texts)
            if q.type == "essay":
                item["graded_count"] = sum(1 for a in texts if a["text"])

        elif q.type == "datetime":
            texts = []
            for idx, a in enumerate(answers):
                if _has_value(a):
                    texts.append({"no": idx + 1, "text": str(a)})
            item["texts"] = texts[-TEXT_LIMIT:]
            item["texts_total"] = len(texts)

        elif q.type in ("matrix_fill", "table_fill"):
            rows = config.get("rows") or []
            cols = config.get("columns") or []
            row_counts = Counter()
            col_counts = Counter()
            for a in valid_answers:
                if not isinstance(a, dict):
                    continue
                for rid, row_val in a.items():
                    if not isinstance(row_val, dict) or not row_val:
                        continue
                    row_counts[rid] += 1
                    for cid, cell in row_val.items():
                        if isinstance(cell, str) and cell.strip():
                            col_counts[cid] += 1
            item["rows"] = [
                {
                    "id": r["id"],
                    "label": r.get("label", ""),
                    "is_hidden": bool(r.get("is_hidden")),
                    "answered_count": row_counts.get(r["id"], 0),
                }
                for r in rows
            ]
            item["columns"] = [
                {
                    "id": c["id"],
                    "label": c.get("label", ""),
                    "is_hidden": bool(c.get("is_hidden")),
                    "answered_count": col_counts.get(c["id"], 0),
                }
                for c in cols
            ]

        elif q.type in ("matrix_single", "matrix_multi"):
            rows = config.get("rows") or []
            opts = config.get("options") or []
            row_stats = []
            for r in rows:
                row_answers = [
                    a.get(r["id"]) for a in valid_answers if isinstance(a, dict) and r["id"] in a
                ]
                row_answered = len(row_answers)
                opt_stats = []
                for o in opts:
                    if q.type == "matrix_single":
                        cnt = sum(1 for x in row_answers if x == o["id"])
                    else:
                        cnt = sum(1 for x in row_answers if isinstance(x, list) and o["id"] in x)
                    opt_stats.append(
                        {
                            "id": o["id"],
                            "label": o.get("label", ""),
                            "is_hidden": bool(o.get("is_hidden")),
                            "count": cnt,
                            "percent": _pct(cnt, row_answered),
                        }
                    )
                row_stats.append(
                    {
                        "id": r["id"],
                        "label": r.get("label", ""),
                        "is_hidden": bool(r.get("is_hidden")),
                        "answered_count": row_answered,
                        "options": opt_stats,
                    }
                )
            item["rows"] = row_stats

        elif q.type == "table_dropdown":
            rows = config.get("rows") or []
            cols = config.get("columns") or []
            row_stats = []
            for r in rows:
                col_stats = []
                for c in cols:
                    counts = Counter()
                    row_col_answered = 0
                    for a in valid_answers:
                        if isinstance(a, dict) and isinstance(a.get(r["id"]), dict):
                            val = a[r["id"]].get(c["id"])
                            if val:
                                counts[val] += 1
                                row_col_answered += 1
                    col_stats.append(
                        {
                            "id": c["id"],
                            "label": c.get("label", ""),
                            "is_hidden": bool(c.get("is_hidden")),
                            "answered_count": row_col_answered,
                            "options": [
                                {
                                    "id": o["id"],
                                    "label": o.get("label", ""),
                                    "is_hidden": bool(o.get("is_hidden")),
                                    "count": counts.get(o["id"], 0),
                                    "percent": _pct(counts.get(o["id"], 0), row_col_answered),
                                }
                                for o in c.get("options") or []
                            ],
                        }
                    )
                row_stats.append(
                    {
                        "id": r["id"],
                        "label": r.get("label", ""),
                        "is_hidden": bool(r.get("is_hidden")),
                        "answered_count": sum(1 for c in col_stats if c["answered_count"] > 0),
                        "columns": col_stats,
                    }
                )
            item["rows"] = row_stats

        question_stats.append(item)

    return {"survey_id": survey.id, "type": survey.type, "overview": overview, "questions": question_stats}
