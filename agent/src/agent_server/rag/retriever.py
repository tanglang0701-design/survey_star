from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from agent_server.config import settings
from agent_server.rag import qdrant_store
from agent_server.rag.embeddings import embed_query, rerank
from agent_server.rag.sparse import sparse_vector
from agent_server.rag.splitter import parse_frontmatter

logger = logging.getLogger("agent.rag.retriever")

MAX_PARENT_CONTENT_CHARS = 1200


@dataclass
class SearchResult:
    citation: dict
    content: str


def _add_usage(usage_tracker: Any, kind: str, tokens: int) -> None:
    if not usage_tracker or tokens <= 0:
        return
    try:
        if kind == "embedding":
            usage_tracker.add_embedding(tokens)
        elif kind == "rerank":
            usage_tracker.add_rerank(tokens)
    except Exception:  # noqa: BLE001
        pass


async def search_help_docs(query: str, top_k: int = 4, usage_tracker: Any = None) -> list[SearchResult]:
    """混合检索（dense+sparse RRF）+ gte-rerank + 回填父块。失败抛异常由调用方降级。"""
    query = (query or "").strip()
    if not query:
        return []
    dense, tokens = await embed_query(query)
    _add_usage(usage_tracker, "embedding", tokens)

    sparse = sparse_vector(query)
    hits = await qdrant_store.search_chunks(dense, sparse, limit=12)
    if not hits:
        return []

    docs_text = [str((h.payload or {}).get("content") or "") for h in hits]
    ranked: list[tuple[int, float]]
    try:
        ranked, rerank_tokens = await rerank(query, docs_text, top_n=max(top_k, 1))
        _add_usage(usage_tracker, "rerank", rerank_tokens)
    except Exception as exc:  # noqa: BLE001
        logger.warning("rerank 失败，降级为混合检索顺序：%s", exc)
        ranked = [(i, float(h.score or 0.0)) for i, h in enumerate(hits[:top_k])]

    ranked = [
        (i, score)
        for i, score in ranked
        if 0 <= i < len(hits) and score >= settings.rerank_min_score
    ][:top_k]
    if not ranked:
        return []

    parent_ids: list[str] = []
    for i, _ in ranked:
        p = hits[i].payload or {}
        pid = p.get("parent_id")
        if pid and pid not in parent_ids:
            parent_ids.append(str(pid))
    parents = await qdrant_store.retrieve_parents(parent_ids)

    results: list[SearchResult] = []
    for i, score in ranked:
        p = hits[i].payload or {}
        parent_payload = parents.get(str(p.get("parent_id") or "")) or {}
        content = str(parent_payload.get("content") or p.get("content") or "")
        if len(content) > MAX_PARENT_CONTENT_CHARS:
            content = content[:MAX_PARENT_CONTENT_CHARS] + "\n…（内容已截断）"
        doc_id = str(p.get("doc_id") or "")
        citation = {
            "doc_id": doc_id,
            "title": str(p.get("doc_title") or doc_id),
            "section": str(p.get("section_path") or ""),
            "slug": f"/help/{doc_id}",
            "snippet": str(p.get("content") or "")[:160],
            "score": round(float(score), 4),
        }
        results.append(SearchResult(citation=citation, content=content))
    return results
