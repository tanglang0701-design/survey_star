from __future__ import annotations

from fastapi import APIRouter, Depends

from agent_server.api.deps import AuthUser, get_current_user
from agent_server.config import settings
from agent_server.memory import clear_memory, delete_memory_item, list_memory

router = APIRouter(prefix="/memory", tags=["agent-memory"])


@router.get("")
async def get_memory(user: AuthUser = Depends(get_current_user)):
    if not settings.memory_enabled:
        return {"items": [], "enabled": False}
    items = await list_memory(user.id)
    return {"items": items, "enabled": True}


@router.delete("")
async def delete_all_memory(user: AuthUser = Depends(get_current_user)):
    if settings.memory_enabled:
        await clear_memory(user.id)
    return {"ok": True}


@router.delete("/{key}")
async def delete_one_memory(key: str, user: AuthUser = Depends(get_current_user)):
    if settings.memory_enabled:
        await delete_memory_item(user.id, key)
    return {"ok": True}
