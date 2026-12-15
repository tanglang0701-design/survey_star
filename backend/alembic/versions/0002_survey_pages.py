"""add survey_pages table for webpage html content

Revision ID: 0002_survey_pages
Revises: 0001_initial
Create Date: 2026-12-14
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_survey_pages"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "survey_star"


def upgrade() -> None:
    op.create_table(
        "survey_pages",
        sa.Column(
            "survey_id",
            sa.BigInteger(),
            sa.ForeignKey("surveys.id", ondelete="CASCADE", name="fk_survey_pages_survey_id_surveys"),
            primary_key=True,
        ),
        sa.Column("html_content", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        schema=SCHEMA,
    )
    # 清理旧版网页类型的区块数据（旧方案以题目区块拼装，已废弃）
    op.execute(
        f'DELETE FROM "{SCHEMA}".survey_questions '
        f'WHERE survey_id IN (SELECT id FROM "{SCHEMA}".surveys WHERE type = \'webpage\')'
    )


def downgrade() -> None:
    op.drop_table("survey_pages", schema=SCHEMA)
