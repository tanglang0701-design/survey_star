import csv
import io
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Response, Survey, SurveyQuestion
from app.services.answer_format import format_answer as _format_answer
from app.services.constants import NON_ANSWERABLE_TYPES, VALID_RESPONSE_STATUSES
from app.services.survey_service import num

TZ_CN = timezone(timedelta(hours=8))


def fmt_time(dt: datetime | None) -> str:
    if not dt:
        return ""
    return dt.astimezone(TZ_CN).strftime("%Y-%m-%d %H:%M:%S")


def safe_cell(value: Any) -> str:
    if value is None:
        return ""
    s = str(value)
    if s and s[0] in ("=", "+", "-", "@"):
        return "'" + s
    return s


def _visible(items: list[dict] | None) -> list[dict]:
    return [it for it in (items or []) if isinstance(it, dict) and not it.get("is_hidden")]


async def build_export(
    db: AsyncSession, survey: Survey, questions: list[SurveyQuestion], fmt: str
) -> tuple[bytes, str, str]:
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

    answerable = [q for q in questions if q.type not in NON_ANSWERABLE_TYPES]
    header = ["答卷编号", "提交时间", "作答耗时(秒)"]
    if survey.type == "exam":
        header += ["总分", "客观题得分", "主观题得分", "是否及格"]
    header += [q.title.strip() or f"题目{q.id}" for q in answerable]

    rows: list[list[Any]] = []
    for idx, r in enumerate(responses, start=1):
        amap = {a.question_id: a.answer for a in r.answers}
        row: list[Any] = [idx, fmt_time(r.submitted_at), r.duration_seconds if r.duration_seconds is not None else ""]
        if survey.type == "exam":
            row += [
                float(r.total_score) if r.total_score is not None else "",
                float(r.objective_score) if r.objective_score is not None else "",
                float(r.subjective_score) if r.subjective_score is not None else "",
                "是" if r.passed else "否",
            ]
        for q in answerable:
            row.append(_format_answer(q, amap.get(q.id)))
        rows.append(row)

    base_name = (survey.title or "问卷").replace("/", "_").replace("\\", "_").strip() or "问卷"
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([safe_cell(h) for h in header])
        for row in rows:
            writer.writerow([safe_cell(v) for v in row])
        data = ("﻿" + buf.getvalue()).encode("utf-8")
        return data, "text/csv; charset=utf-8", f"{base_name}-答卷.csv"

    wb = Workbook()
    ws = wb.active
    ws.title = "答卷明细"
    ws.append([safe_cell(h) for h in header])
    header_fill = PatternFill("solid", fgColor="E8EEFF")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for row in rows:
        ws.append([safe_cell(v) for v in row])
    widths: dict[int, int] = {}
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
        for cell in row:
            text = "" if cell.value is None else str(cell.value)
            # 粗略按中文占 2 宽度估算
            width = sum(2 if ord(ch) > 127 else 1 for ch in text)
            widths[cell.column] = min(max(widths.get(cell.column, 8), width + 2), 48)
            if cell.row > 1:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    for col_idx, width in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width
    ws.freeze_panes = "A2"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"{base_name}-答卷.xlsx"
