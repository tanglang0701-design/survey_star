import mimetypes

from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.services.help_service import get_doc, list_docs, rag_payload, resolve_asset

router = APIRouter(prefix="/help", tags=["help"])


@router.get("/docs")
async def help_docs():
    items = list_docs()
    return {"items": items, "total": len(items)}


@router.get("/docs/{slug}")
async def help_doc(slug: str):
    return get_doc(slug)


@router.get("/assets/{asset_path:path}")
async def help_asset(asset_path: str):
    path = resolve_asset(asset_path)
    media_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    return FileResponse(
        str(path),
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/rag")
async def help_rag():
    """供后续 AI 功能（RAG）读取的帮助文档语料。"""
    return rag_payload()
