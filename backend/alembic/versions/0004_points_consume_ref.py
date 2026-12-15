"""add unique ref index on ai_point_transactions for idempotent consumes

Revision ID: 0004_points_consume_ref
Revises: 0003_api_tokens
Create Date: 2026-12-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_points_consume_ref"
down_revision: Union[str, None] = "0003_api_tokens"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "survey_star"


def upgrade() -> None:
    op.create_index(
        "uq_ai_point_transactions_ref",
        "ai_point_transactions",
        ["user_id", "ref_type", "ref_id"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("ref_type IS NOT NULL AND ref_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_ai_point_transactions_ref",
        table_name="ai_point_transactions",
        schema=SCHEMA,
    )
