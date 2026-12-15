"""init agent schema tables

Revision ID: 0001_init_agent_schema
Revises:
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0001_init_agent_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS agent.threads (
      id UUID PRIMARY KEY,
      user_id BIGINT NOT NULL,
      title VARCHAR(50) NOT NULL DEFAULT '新会话',
      title_source VARCHAR(16) NOT NULL DEFAULT 'auto',
      created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
      updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_agent_threads_user_updated ON agent.threads (user_id, updated_at DESC)",
    """
    CREATE TABLE IF NOT EXISTS agent.runs (
      id UUID PRIMARY KEY,
      thread_id UUID NOT NULL REFERENCES agent.threads(id) ON DELETE CASCADE,
      user_id BIGINT NOT NULL,
      kind VARCHAR(16) NOT NULL,
      status VARCHAR(16) NOT NULL,
      user_message_id UUID NULL,
      assistant_message_id UUID NULL,
      base_checkpoint_id VARCHAR(128) NULL,
      result_checkpoint_id VARCHAR(128) NULL,
      last_seq INTEGER NOT NULL DEFAULT 0,
      usage JSONB NOT NULL DEFAULT '{}'::jsonb,
      points INTEGER NULL,
      billing_status VARCHAR(16) NULL,
      error JSONB NULL,
      started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
      finished_at TIMESTAMPTZ NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_agent_runs_thread ON agent.runs (thread_id, started_at DESC)",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_runs_active_per_thread ON agent.runs (thread_id) WHERE status IN ('running', 'waiting_input')",
    """
    CREATE TABLE IF NOT EXISTS agent.messages (
      id UUID PRIMARY KEY,
      thread_id UUID NOT NULL REFERENCES agent.threads(id) ON DELETE CASCADE,
      user_id BIGINT NOT NULL,
      run_id UUID NULL REFERENCES agent.runs(id) ON DELETE SET NULL,
      role VARCHAR(16) NOT NULL,
      blocks JSONB NOT NULL DEFAULT '[]'::jsonb,
      status VARCHAR(16) NOT NULL DEFAULT 'done',
      position INTEGER NOT NULL,
      usage JSONB NULL,
      error JSONB NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
      updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_messages_thread_position ON agent.messages (thread_id, position) WHERE status <> 'superseded'",
    "CREATE INDEX IF NOT EXISTS ix_agent_messages_thread_created ON agent.messages (thread_id, created_at)",
    """
    CREATE TABLE IF NOT EXISTS agent.events (
      id BIGSERIAL PRIMARY KEY,
      run_id UUID NOT NULL REFERENCES agent.runs(id) ON DELETE CASCADE,
      thread_id UUID NOT NULL REFERENCES agent.threads(id) ON DELETE CASCADE,
      seq INTEGER NOT NULL,
      type VARCHAR(32) NOT NULL,
      payload JSONB NOT NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_events_run_seq ON agent.events (run_id, seq)",
    "CREATE INDEX IF NOT EXISTS ix_agent_events_thread_id ON agent.events (thread_id, id)",
    """
    CREATE TABLE IF NOT EXISTS agent.artifacts (
      id UUID PRIMARY KEY,
      thread_id UUID NOT NULL REFERENCES agent.threads(id) ON DELETE CASCADE,
      user_id BIGINT NOT NULL,
      survey_id BIGINT NOT NULL,
      type VARCHAR(16) NOT NULL,
      title VARCHAR(255) NOT NULL,
      status VARCHAR(16) NOT NULL,
      slug VARCHAR(128) NULL,
      public_url TEXT NULL,
      question_count INTEGER NULL,
      meta JSONB NOT NULL DEFAULT '{}'::jsonb,
      created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
      updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_artifacts_thread_survey ON agent.artifacts (thread_id, survey_id)",
    """
    CREATE TABLE IF NOT EXISTS agent.interactions (
      id UUID PRIMARY KEY,
      thread_id UUID NOT NULL REFERENCES agent.threads(id) ON DELETE CASCADE,
      run_id UUID NOT NULL REFERENCES agent.runs(id) ON DELETE CASCADE,
      message_id UUID NULL REFERENCES agent.messages(id) ON DELETE SET NULL,
      kind VARCHAR(16) NOT NULL,
      source_agent VARCHAR(32) NOT NULL DEFAULT 'main',
      langgraph_interrupt_id VARCHAR(128) NULL,
      payload JSONB NOT NULL,
      status VARCHAR(16) NOT NULL DEFAULT 'pending',
      response JSONB NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
      resolved_at TIMESTAMPTZ NULL
    )
    """,
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_interactions_pending_per_run ON agent.interactions (run_id) WHERE status = 'pending'",
    "CREATE INDEX IF NOT EXISTS ix_agent_interactions_thread_status ON agent.interactions (thread_id, status)",
    """
    CREATE TABLE IF NOT EXISTS agent.rag_documents (
      doc_id VARCHAR(128) PRIMARY KEY,
      content_hash VARCHAR(64) NOT NULL,
      title VARCHAR(255) NOT NULL,
      parent_count INTEGER NOT NULL DEFAULT 0,
      chunk_count INTEGER NOT NULL DEFAULT 0,
      indexed_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
]


def upgrade() -> None:
    for stmt in STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for table in (
        "rag_documents",
        "interactions",
        "artifacts",
        "events",
        "messages",
        "runs",
        "threads",
    ):
        op.execute(f"DROP TABLE IF EXISTS agent.{table}")
