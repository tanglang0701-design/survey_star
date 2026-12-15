from __future__ import annotations

from agent_server.config import settings
from agent_server.store import get_store

MEMORY_NAMESPACE_PREFIX = "agent_memory"


def memory_namespace(user_id: int) -> tuple[str, str]:
    return (MEMORY_NAMESPACE_PREFIX, str(user_id))


def memory_file_path(key: str) -> str:
    """StoreBackend 内部路径：CompositeBackend 把 /memories/xxx.md 路由为 /xxx.md。"""
    return f"/{key}.md"


async def get_memory_text(user_id: int, key: str) -> tuple[str | None, str | None]:
    """读取单个记忆文件，返回 (content, updated_at)。不存在返回 (None, None)。"""
    store = get_store()
    item = await store.aget(memory_namespace(user_id), memory_file_path(key))
    if item is None:
        return None, None
    value = item.value or {}
    content = value.get("content")
    updated = value.get("modified_at") or getattr(item, "updated_at", None)
    if updated is not None and not isinstance(updated, str):
        updated = updated.isoformat()
    return (content if isinstance(content, str) else None), updated


async def list_memory(user_id: int) -> list[dict]:
    items: list[dict] = []
    for key in settings.memory_key_list:
        content, updated = await get_memory_text(user_id, key)
        if content and content.strip():
            items.append({"key": key, "text": content, "updated_at": updated})
    return items


async def delete_memory_item(user_id: int, key: str) -> bool:
    if key not in settings.memory_key_list:
        return False
    store = get_store()
    try:
        await store.adelete(memory_namespace(user_id), memory_file_path(key))
    except Exception:  # noqa: BLE001
        pass
    return True


async def clear_memory(user_id: int) -> None:
    store = get_store()
    for key in settings.memory_key_list:
        try:
            await store.adelete(memory_namespace(user_id), memory_file_path(key))
        except Exception:  # noqa: BLE001
            pass
