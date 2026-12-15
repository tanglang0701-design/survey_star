"""帮助中心文档服务：扫描 help/ 目录，解析 Markdown frontmatter，供网页与后续 RAG 使用。"""
import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException

from app.core.config import BASE_DIR

HELP_DIR = (BASE_DIR.parent / "help").resolve()
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
SLUG_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    text = text.lstrip("﻿").replace("\r\n", "\n")
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            header_raw = text[4:end]
            rest = text[end + 4 :]
            # 去掉结束标记后紧跟的换行
            rest = rest.lstrip("\n")
            return _parse_header(header_raw), rest
    return {}, text


def _parse_header(header: str) -> dict[str, str]:
    data: dict[str, str] = {}
    for line in header.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip().lower()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        data[key] = val
    return data


def _as_list(value: str | None) -> list[str]:
    if not value:
        return []
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    return [p.strip() for p in re.split(r"[,，、]", value) if p.strip()]


def _heading_title(body: str, fallback: str) -> str:
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("# "):
            return s[2:].strip() or fallback
    return fallback


def _plain_summary(body: str) -> str:
    for line in body.splitlines():
        s = line.strip()
        if (
            not s
            or s.startswith("#")
            or s.startswith("!")
            or s.startswith("|")
            or s.startswith(">")
            or s.startswith("```")
        ):
            continue
        s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
        s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
        s = re.sub(r"<[^>]+>", "", s)
        s = re.sub(r"[*_`]", "", s)
        s = re.sub(r"^[-*+\d.]+\s*", "", s)
        s = s.strip()
        if s:
            return s[:120]
    return ""


def _doc_meta(path: Path, header: dict[str, str], body: str) -> dict:
    slug = path.stem
    try:
        order = int(header.get("order", "100"))
    except ValueError:
        order = 100
    updated = header.get("updated") or datetime.fromtimestamp(
        path.stat().st_mtime, tz=timezone.utc
    ).strftime("%Y-%m-%d")
    return {
        "slug": slug,
        "id": slug,
        "title": header.get("title") or _heading_title(body, slug),
        "summary": header.get("summary") or _plain_summary(body),
        "order": order,
        "tags": _as_list(header.get("tags")),
        "keywords": _as_list(header.get("keywords")),
        "updated": updated,
    }


def _doc_files() -> list[Path]:
    if not HELP_DIR.exists():
        return []
    files: list[Path] = []
    for p in sorted(HELP_DIR.glob("*.md")):
        if p.name.lower() == "readme.md" or p.name.startswith("_"):
            continue
        if SLUG_RE.match(p.stem):
            files.append(p)
    return files


def list_docs() -> list[dict]:
    docs: list[dict] = []
    for p in _doc_files():
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        header, body = _split_frontmatter(text)
        docs.append(_doc_meta(p, header, body))
    docs.sort(key=lambda d: (d["order"], d["title"]))
    return docs


def get_doc(slug: str) -> dict:
    if not SLUG_RE.match(slug) or slug.lower() == "readme" or slug.startswith("_"):
        raise HTTPException(status_code=404, detail="帮助文档不存在")
    path = HELP_DIR / f"{slug}.md"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="帮助文档不存在")
    text = path.read_text(encoding="utf-8")
    header, body = _split_frontmatter(text)
    meta = _doc_meta(path, header, body)
    meta["content"] = body
    return meta


def rag_payload() -> dict:
    """RAG 语料：全部文档的元数据与完整 Markdown 正文。"""
    items = [get_doc(d["slug"]) for d in list_docs()]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(items),
        "items": items,
    }


def resolve_asset(asset_path: str) -> Path:
    candidate = (HELP_DIR / asset_path).resolve()
    try:
        candidate.relative_to(HELP_DIR)
    except ValueError:
        raise HTTPException(status_code=404, detail="资源不存在")
    if not candidate.is_file() or candidate.suffix.lower() not in IMAGE_EXTS:
        raise HTTPException(status_code=404, detail="资源不存在")
    return candidate
