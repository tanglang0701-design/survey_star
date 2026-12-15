from __future__ import annotations

import hashlib
import logging
import math
import re
from collections import Counter

import jieba

logger = logging.getLogger("agent.rag.sparse")

_TOKEN_RE = re.compile(r"[\w一-鿿]+")
_STOPWORDS = {
    "的", "了", "和", "与", "是", "在", "对", "也", "就", "都", "而", "及", "或", "一个", "可以", "如果",
    "你", "我", "他", "它", "我们", "你们", "他们", "这", "那", "这个", "那个", "什么", "怎么", "如何",
    "请", "吗", "呢", "吧", "啊", "等", "中", "上", "下", "里", "为", "以", "被", "把", "让", "从", "到",
    "a", "an", "the", "is", "are", "to", "of", "and", "or", "in", "on", "for", "with",
}


def tokenize(text: str) -> list[str]:
    if not text:
        return []
    tokens: list[str] = []
    for tok in jieba.lcut(text.lower()):
        tok = tok.strip()
        if not tok or tok in _STOPWORDS:
            continue
        if not _TOKEN_RE.fullmatch(tok):
            continue
        tokens.append(tok)
    return tokens


def term_index(term: str) -> int:
    digest = hashlib.blake2b(term.encode("utf-8"), digest_size=4).digest()
    return int.from_bytes(digest, "big")


def sparse_vector(text: str) -> dict:
    """返回 Qdrant SparseVector 结构所需的 {indices, values}。"""
    tokens = tokenize(text)
    if not tokens:
        return {"indices": [], "values": []}
    counts = Counter(tokens)
    # 同一索引冲突时值相加，保证确定性
    acc: dict[int, float] = {}
    for term, tf in counts.items():
        idx = term_index(term)
        acc[idx] = acc.get(idx, 0.0) + (1.0 + math.log(tf))
    indices = sorted(acc.keys())
    values = [round(acc[i], 5) for i in indices]
    return {"indices": indices, "values": values}
