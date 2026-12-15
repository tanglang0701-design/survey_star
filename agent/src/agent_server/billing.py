from __future__ import annotations

import asyncio
import logging
import math
from typing import Any

from agent_server.backend_client import consume_points
from agent_server.config import settings

logger = logging.getLogger("agent.billing")


class UsageTracker:
    def __init__(self) -> None:
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.reasoning_tokens = 0
        self.cache_hit_tokens = 0
        self.embedding_tokens = 0
        self.rerank_tokens = 0

    def add_llm(self, usage_metadata: dict | None, token_usage: dict | None) -> None:
        um = usage_metadata or {}
        tu = token_usage or {}
        prompt = int(um.get("input_tokens") or 0)
        completion = int(um.get("output_tokens") or 0)
        if not prompt and not completion:
            prompt = int(tu.get("prompt_tokens") or 0)
            completion = int(tu.get("completion_tokens") or 0)
        self.prompt_tokens += prompt
        self.completion_tokens += completion
        if isinstance(tu, dict):
            self.cache_hit_tokens += int(tu.get("prompt_cache_hit_tokens") or 0)
            details = tu.get("completion_tokens_details") or {}
            if isinstance(details, dict):
                self.reasoning_tokens += int(details.get("reasoning_tokens") or 0)

    def add_embedding(self, tokens: int) -> None:
        self.embedding_tokens += max(0, int(tokens))

    def add_rerank(self, tokens: int) -> None:
        self.rerank_tokens += max(0, int(tokens))

    def to_dict(self) -> dict:
        total = (
            self.prompt_tokens
            + self.completion_tokens
            + self.embedding_tokens
            + self.rerank_tokens
        )
        weighted = round(
            self.prompt_tokens * settings.weight_prompt
            + self.completion_tokens * settings.weight_completion
            + self.embedding_tokens * settings.weight_embed
            + self.rerank_tokens * settings.weight_rerank
        )
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "reasoning_tokens": self.reasoning_tokens,
            "cache_hit_tokens": self.cache_hit_tokens,
            "embedding_tokens": self.embedding_tokens,
            "rerank_tokens": self.rerank_tokens,
            "total_tokens": total,
            "weighted_tokens": weighted,
        }


def accumulate_llm_result(tracker: UsageTracker, response: Any) -> None:
    """从 langchain LLMResult 提取 usage 并累加（兼容 usage_metadata / response_metadata.token_usage / llm_output）。"""
    found = False
    for gen_list in getattr(response, "generations", []) or []:
        for gen in gen_list or []:
            msg = getattr(gen, "message", None)
            if msg is None:
                continue
            um = getattr(msg, "usage_metadata", None)
            rm = getattr(msg, "response_metadata", None) or {}
            tu = rm.get("token_usage") or rm.get("usage") if isinstance(rm, dict) else None
            if um or tu:
                tracker.add_llm(um if isinstance(um, dict) else None, tu if isinstance(tu, dict) else None)
                found = True
    if not found:
        llm_output = getattr(response, "llm_output", None) or {}
        if isinstance(llm_output, dict):
            tu = llm_output.get("token_usage") or llm_output.get("usage")
            if isinstance(tu, dict) and tu:
                tracker.add_llm(None, tu)


def compute_points(usage: dict) -> int:
    total = int(usage.get("total_tokens") or 0)
    if total <= 0:
        return 0
    weighted = int(usage.get("weighted_tokens") or total)
    per_point = max(1, settings.tokens_per_point)
    return max(settings.points_min_per_run, math.ceil(weighted / per_point))


async def settle_billing(
    jwt: str,
    run_id: str,
    thread_title: str,
    usage: dict,
) -> dict:
    """按 run 结算一次点数，返回 {points, balance, billing_status, billing_warning}。"""
    points = compute_points(usage)
    if points <= 0:
        return {"points": 0, "balance": None, "billing_status": "skipped", "billing_warning": None}

    remark = f"AI 助手对话（{(thread_title or '新会话')[:40]}）"
    last_error = ""
    for attempt in range(3):
        try:
            status, body = await consume_points(
                jwt, points, remark, ref_type="agent_run", ref_id=str(run_id)
            )
            if status == 200:
                return {
                    "points": points,
                    "balance": body.get("balance"),
                    "billing_status": "charged",
                    "billing_warning": None,
                }
            if status == 402:
                logger.warning("billing insufficient points run=%s points=%s", run_id, points)
                return {
                    "points": points,
                    "balance": body.get("balance"),
                    "billing_status": "failed",
                    "billing_warning": "AI 点数不足，本轮未能完成扣费",
                }
            last_error = f"HTTP {status}: {body}"
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
        if attempt < 2:
            await asyncio.sleep(1.0 if attempt == 0 else 2.0)
    logger.error("billing failed run=%s points=%s err=%s", run_id, points, last_error)
    return {
        "points": points,
        "balance": None,
        "billing_status": "failed",
        "billing_warning": "本轮扣费失败，已记录待对账",
    }
