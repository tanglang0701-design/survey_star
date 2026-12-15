from __future__ import annotations

import asyncio
import logging

import httpx

from agent_server.config import settings

logger = logging.getLogger("agent.rag.embeddings")

_client: httpx.AsyncClient | None = None


class EmbeddingError(Exception):
    pass


class RerankError(Exception):
    pass


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            trust_env=False,
            timeout=httpx.Timeout(60.0, connect=5.0),
        )
    return _client


async def close_clients() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def _request_with_retry(method: str, url: str, **kwargs) -> httpx.Response:
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {settings.bailian_api_key}"
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            resp = await _get_client().request(method, url, headers=headers, **kwargs)
            if resp.status_code == 429 or resp.status_code >= 500:
                last_err = EmbeddingError(f"HTTP {resp.status_code}: {resp.text[:200]}")
            elif resp.status_code >= 400:
                raise EmbeddingError(f"HTTP {resp.status_code}: {resp.text[:300]}")
            else:
                return resp
        except EmbeddingError:
            raise
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        await asyncio.sleep(1.0 * (attempt + 1))
    raise EmbeddingError(str(last_err) if last_err else "embedding/rerank request failed")


async def embed_texts(texts: list[str]) -> tuple[list[list[float]], int]:
    """百炼 text-embedding-v3，compatible-mode；每批 ≤ embedding_batch_size(10)。"""
    if not texts:
        return [], 0
    if not settings.bailian_api_key:
        raise EmbeddingError("未配置 BAILIAN_API_KEY")
    url = settings.bailian_base_url.rstrip("/") + "/embeddings"
    vectors: list[list[float]] = []
    total_tokens = 0
    batch_size = max(1, min(settings.embedding_batch_size, 10))
    for start in range(0, len(texts), batch_size):
        batch = [t[:8000] if t else " " for t in texts[start : start + batch_size]]
        resp = await _request_with_retry(
            "POST",
            url,
            json={
                "model": settings.embedding_model,
                "input": batch,
                "dimensions": settings.embedding_dim,
                "encoding_format": "float",
            },
        )
        data = resp.json()
        items = sorted(data.get("data", []), key=lambda x: x.get("index", 0))
        for item in items:
            vectors.append(item["embedding"])
        usage = data.get("usage") or {}
        total_tokens += int(usage.get("total_tokens") or usage.get("input_tokens") or 0)
    if len(vectors) != len(texts):
        raise EmbeddingError(f"embedding 返回数量不一致: {len(vectors)} != {len(texts)}")
    return vectors, total_tokens


async def embed_query(text: str) -> tuple[list[float], int]:
    vecs, tokens = await embed_texts([text])
    return vecs[0], tokens


async def rerank(query: str, documents: list[str], top_n: int | None = None) -> tuple[list[tuple[int, float]], int]:
    """gte-rerank 重排，返回 [(原始 index, score)] 与 token 用量。"""
    if not documents:
        return [], 0
    if not settings.bailian_api_key:
        raise RerankError("未配置 BAILIAN_API_KEY")
    resp = await _request_with_retry(
        "POST",
        settings.rerank_api_url,
        json={
            "model": settings.rerank_model,
            "input": {"query": query, "documents": [d[:4000] for d in documents]},
            "parameters": {"return_documents": False, "top_n": top_n or settings.rerank_top_k},
        },
    )
    data = resp.json()
    results = ((data.get("output") or {}).get("results")) or []
    pairs = [
        (int(r.get("index", 0)), float(r.get("relevance_score", 0.0)))
        for r in results
    ]
    usage = data.get("usage") or {}
    tokens = int(usage.get("total_tokens") or 0)
    if not tokens:
        # 缺失时按字符数估算
        tokens = int(sum(len(query) + len(d) for d in documents) / 1.5)
        logger.warning("rerank usage 缺失，按字符估算 tokens=%s", tokens)
    return pairs, tokens
