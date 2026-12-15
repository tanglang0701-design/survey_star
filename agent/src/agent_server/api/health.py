from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import func, select

from agent_server import __version__
from agent_server.config import settings
from agent_server.db import session_scope
from agent_server.models import RagDocument
from agent_server.rag import qdrant_store

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    db_ok = False
    indexed_docs = 0
    try:
        async with session_scope() as db:
            indexed_docs = int(await db.scalar(select(func.count()).select_from(RagDocument)) or 0)
            db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False

    qdrant_ok = False
    try:
        qdrant_ok = await qdrant_store.get_qdrant().collection_exists(
            settings.qdrant_chunks_collection
        )
    except Exception:  # noqa: BLE001
        qdrant_ok = False

    return {
        "status": "ok",
        "name": "surveystar-agent",
        "version": __version__,
        "db": db_ok,
        "qdrant": qdrant_ok,
        "indexed_docs": indexed_docs,
    }
