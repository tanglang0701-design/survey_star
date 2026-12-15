import logging
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

SURVEY_API_BASE = os.getenv("SURVEY_API_BASE", "http://127.0.0.1:8000").rstrip("/")
SURVEY_WEB_BASE = os.getenv("SURVEY_WEB_BASE", "http://127.0.0.1:8000").rstrip("/")
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8200"))
MCP_PATH = os.getenv("MCP_PATH", "/mcp")
LOG_LEVEL = os.getenv("LOG_LEVEL", "info")
GUIDES_DIR = BASE_DIR / "guides"

GUIDE_TOPICS = ("usage", "question-types", "exam", "webpage", "report")


def _csv_env(name: str, default: str) -> list[str]:
    value = os.getenv(name, default)
    return [item.strip() for item in value.split(",") if item.strip()]


# 生产环境必须把公网域名加入 MCP_ALLOWED_HOSTS，否则 Streamable HTTP 会返回 421。
MCP_ALLOWED_HOSTS = _csv_env(
    "MCP_ALLOWED_HOSTS",
    "localhost,127.0.0.1,localhost:*,127.0.0.1:*",
)
MCP_ALLOWED_ORIGINS = _csv_env("MCP_ALLOWED_ORIGINS", "")

LOG = logging.getLogger("surveystar.mcp")
if not logging.getLogger().handlers:
    logging.basicConfig(level=getattr(logging, LOG_LEVEL.upper(), logging.INFO))
