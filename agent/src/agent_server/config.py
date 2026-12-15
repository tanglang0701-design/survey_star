from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # agent/
PROJECT_ROOT = BASE_DIR.parent  # survey_star/


class Settings(BaseSettings):
    app_host: str = "127.0.0.1"
    app_port: int = 8300

    # 存储
    database_url: str = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/postgres"
    db_schema: str = "agent"

    # 上游服务
    backend_api_base: str = "http://127.0.0.1:8000"
    mcp_url: str = "http://127.0.0.1:8200/mcp"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # DeepSeek
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-reasoner"
    deepseek_fallback_model: str = "deepseek-chat"

    # 阿里百炼（注意：不要使用 DASHSCOPE_API_KEY，本机系统环境变量有失效旧值）
    bailian_api_key: str = ""
    bailian_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    rerank_api_url: str = "https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank"
    embedding_model: str = "text-embedding-v3"
    embedding_dim: int = 1024
    embedding_batch_size: int = 10
    rerank_model: str = "gte-rerank-v2"
    rerank_top_k: int = 4
    rerank_min_score: float = 0.0

    # Qdrant
    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_api_key: str = ""
    qdrant_chunks_collection: str = "rag_chunks"
    qdrant_parents_collection: str = "rag_parents"

    # RAG 切分
    chunk_max_chars: int = 800
    parent_max_chars: int = 3000
    parent_target_chars: int = 2000

    # 目录（相对 agent/ 目录）
    help_dir: str = "../help"
    skills_dir: str = "../skills"
    workspace_root: str = "./data/workspace"

    # 计费
    tokens_per_point: int = 1000
    points_min_per_run: int = 1
    weight_prompt: float = 1.0
    weight_completion: float = 1.0
    weight_embed: float = 1.0
    weight_rerank: float = 1.0

    # 运行参数
    event_flush_ms: int = 150
    message_flush_ms: int = 300
    sse_heartbeat_seconds: int = 15
    stale_waiting_hours: int = 24
    max_tool_result_bytes: int = 8192
    max_args_bytes: int = 4096
    rate_limit_messages_per_minute: int = 20
    rate_limit_concurrent_runs_per_user: int = 3
    llm_recursion_limit: int = 80

    # 长期记忆
    memory_enabled: bool = True
    memory_max_chars: int = 2000
    memory_keys: str = "profile,survey_preferences,exam_preferences,webpage_preferences,notes"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

    @property
    def psycopg_dsn(self) -> str:
        """把 SQLAlchemy 的 asyncpg DSN 转成 psycopg 可用的 DSN。"""
        dsn = self.database_url
        dsn = dsn.replace("postgresql+asyncpg://", "postgresql://", 1)
        dsn = dsn.replace("postgresql+psycopg://", "postgresql://", 1)
        return dsn

    @property
    def help_path(self) -> Path:
        return _resolve(self.help_dir)

    @property
    def skills_path(self) -> Path:
        return _resolve(self.skills_dir)

    @property
    def workspace_path(self) -> Path:
        return _resolve(self.workspace_root)

    @property
    def memory_key_list(self) -> list[str]:
        return [k.strip() for k in self.memory_keys.split(",") if k.strip()]


def _resolve(value: str) -> Path:
    p = Path(value)
    if not p.is_absolute():
        p = (BASE_DIR / p).resolve()
    return p


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
