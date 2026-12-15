"""构建/增量更新帮助文档 RAG 索引。

用法：
  cd agent && uv run python scripts/index_help.py            # 增量索引
  cd agent && uv run python scripts/index_help.py --recreate # 重建两个 collection 后全量索引
  cd agent && uv run python scripts/index_help.py --dry-run
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AGENT_DIR / "src"))

from agent_server.compat import ensure_windows_selector_loop  # noqa: E402
from agent_server.db import dispose_engine  # noqa: E402
from agent_server.rag import qdrant_store  # noqa: E402
from agent_server.rag.embeddings import close_clients  # noqa: E402
from agent_server.rag.indexer import index_help  # noqa: E402


ensure_windows_selector_loop()


async def run(args) -> None:
    try:
        stats = await index_help(recreate=args.recreate, dry_run=args.dry_run)
        print(json.dumps(stats, ensure_ascii=False, indent=2))
    finally:
        await close_clients()
        await qdrant_store.close_qdrant()
        await dispose_engine()


def main() -> None:
    parser = argparse.ArgumentParser(description="surveyStar 帮助文档 RAG 索引")
    parser.add_argument("--recreate", action="store_true", help="删除并重建 Qdrant collection 后全量索引")
    parser.add_argument("--dry-run", action="store_true", help="仅统计文档数量，不写入")
    args = parser.parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
