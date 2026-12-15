from __future__ import annotations

import logging

from qdrant_client import AsyncQdrantClient, models

from agent_server.config import settings

logger = logging.getLogger("agent.rag.qdrant")

_client: AsyncQdrantClient | None = None


def get_qdrant() -> AsyncQdrantClient:
    global _client
    if _client is None:
        _client = AsyncQdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key or None,
            timeout=30,
        )
    return _client


async def close_qdrant() -> None:
    global _client
    if _client is not None:
        await _client.close()
    _client = None


def _parent_id_filter(parent_ids: list[str]) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key="parent_id", match=models.MatchAny(any=parent_ids))]
    )


async def ensure_collections(recreate: bool = False) -> None:
    client = get_qdrant()
    chunks = settings.qdrant_chunks_collection
    parents = settings.qdrant_parents_collection
    if recreate:
        for name in (chunks, parents):
            try:
                if await client.collection_exists(name):
                    await client.delete_collection(name)
            except Exception as exc:  # noqa: BLE001
                logger.warning("delete collection %s failed: %s", name, exc)

    if not await client.collection_exists(chunks):
        await client.create_collection(
            collection_name=chunks,
            vectors_config={"dense": models.VectorParams(size=settings.embedding_dim, distance=models.Distance.COSINE)},
            sparse_vectors_config={"sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)},
        )
        for field in ("doc_id", "parent_id"):
            await client.create_payload_index(chunks, field_name=field, field_schema=models.PayloadSchemaType.KEYWORD)

    if not await client.collection_exists(parents):
        await client.create_collection(
            collection_name=parents,
            vectors_config={"dummy": models.VectorParams(size=1, distance=models.Distance.COSINE)},
        )


async def delete_doc_points(doc_id: str) -> None:
    client = get_qdrant()
    for name in (settings.qdrant_chunks_collection, settings.qdrant_parents_collection):
        await client.delete(
            collection_name=name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[models.FieldCondition(key="doc_id", match=models.MatchValue(value=doc_id))]
                )
            ),
        )


async def search_chunks(dense: list[float], sparse: dict, limit: int = 12):
    client = get_qdrant()
    sparse_vec = models.SparseVector(indices=sparse["indices"], values=sparse["values"])
    res = await client.query_points(
        collection_name=settings.qdrant_chunks_collection,
        prefetch=[
            models.Prefetch(query=dense, using="dense", limit=20),
            models.Prefetch(query=sparse_vec, using="sparse", limit=20),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=limit,
        with_payload=True,
    )
    return list(res.points or [])


async def retrieve_parents(parent_ids: list[str]) -> dict[str, dict]:
    if not parent_ids:
        return {}
    client = get_qdrant()
    records = await client.retrieve(
        collection_name=settings.qdrant_parents_collection,
        ids=parent_ids,
        with_payload=True,
        with_vectors=False,
    )
    return {str(r.id): (r.payload or {}) for r in records}
