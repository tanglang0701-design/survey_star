from __future__ import annotations

import logging

from qdrant_client import models
from sqlalchemy import delete, select

from agent_server.config import settings
from agent_server.db import session_scope
from agent_server.models import RagDocument
from agent_server.rag import qdrant_store
from agent_server.rag.embeddings import embed_texts
from agent_server.rag.sparse import sparse_vector
from agent_server.rag.splitter import HelpDoc, load_help_docs

logger = logging.getLogger("agent.rag.indexer")


async def index_help(recreate: bool = False, dry_run: bool = False) -> dict:
    docs = load_help_docs(settings.help_path)
    stats = {
        "docs_total": len(docs),
        "docs_updated": 0,
        "docs_skipped": 0,
        "docs_removed": 0,
        "parents": 0,
        "chunks": 0,
        "embedding_tokens": 0,
    }
    if dry_run:
        return stats

    await qdrant_store.ensure_collections(recreate=recreate)
    client = qdrant_store.get_qdrant()

    async with session_scope() as db:
        existing_rows = (await db.scalars(select(RagDocument))).all()
        existing = {r.doc_id: r for r in existing_rows}

    local_ids = {d.doc_id for d in docs}
    # 删除已不存在的文档
    for doc_id in list(existing.keys()):
        if doc_id not in local_ids:
            await qdrant_store.delete_doc_points(doc_id)
            async with session_scope() as db:
                await db.execute(delete(RagDocument).where(RagDocument.doc_id == doc_id))
                await db.commit()
            stats["docs_removed"] += 1

    for doc in docs:
        row = existing.get(doc.doc_id)
        if not recreate and row is not None and row.content_hash == doc.content_hash:
            stats["docs_skipped"] += 1
            continue
        try:
            await _index_one(client, doc)
            stats["docs_updated"] += 1
            stats["parents"] += len(doc.parents)
            stats["chunks"] += len(doc.chunks)
        except Exception as exc:  # noqa: BLE001
            logger.exception("index doc %s failed: %s", doc.doc_id, exc)
            raise
        async with session_scope() as db:
            row = await db.get(RagDocument, doc.doc_id)
            if row is None:
                row = RagDocument(doc_id=doc.doc_id, content_hash=doc.content_hash, title=doc.title)
                db.add(row)
            row.content_hash = doc.content_hash
            row.title = doc.title
            row.parent_count = len(doc.parents)
            row.chunk_count = len(doc.chunks)
            await db.commit()
    return stats


async def _index_one(client, doc: HelpDoc) -> None:
    if not doc.chunks:
        return
    await qdrant_store.delete_doc_points(doc.doc_id)

    embed_inputs = [
        f"{doc.title} / {c.section_path}\n{c.content}" for c in doc.chunks
    ]
    vectors, tokens = await embed_texts(embed_inputs)
    logger.info("embedded %s chunks=%s tokens=%s", doc.doc_id, len(vectors), tokens)

    chunk_points = []
    for c, vec in zip(doc.chunks, vectors):
        sv = sparse_vector(f"{c.section_path}\n{c.content}")
        chunk_points.append(
            models.PointStruct(
                id=c.chunk_id,
                vector={
                    "dense": vec,
                    "sparse": models.SparseVector(indices=sv["indices"], values=sv["values"]),
                },
                payload={
                    "doc_id": doc.doc_id,
                    "doc_title": doc.title,
                    "section_path": c.section_path,
                    "parent_id": c.parent_id,
                    "chunk_index": c.chunk_index,
                    "content": c.content,
                    "content_hash": doc.content_hash,
                    "updated_at": doc.updated,
                },
            )
        )
    parent_points = [
        models.PointStruct(
            id=p.parent_id,
            vector={"dummy": [0.0]},
            payload={
                "doc_id": doc.doc_id,
                "doc_title": doc.title,
                "section_path": p.section_path,
                "content": p.content,
                "updated_at": doc.updated,
            },
        )
        for p in doc.parents
    ]

    for start in range(0, len(chunk_points), 64):
        await client.upsert(
            collection_name=settings.qdrant_chunks_collection,
            points=chunk_points[start : start + 64],
            wait=True,
        )
    for start in range(0, len(parent_points), 64):
        await client.upsert(
            collection_name=settings.qdrant_parents_collection,
            points=parent_points[start : start + 64],
            wait=True,
        )
