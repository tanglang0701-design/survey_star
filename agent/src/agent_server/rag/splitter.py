from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from agent_server.config import settings

HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
UUID_NAMESPACE = uuid.NAMESPACE_URL


@dataclass
class ParentChunk:
    parent_id: str
    doc_id: str
    doc_title: str
    section_path: str
    content: str


@dataclass
class ChildChunk:
    chunk_id: str
    parent_id: str
    doc_id: str
    doc_title: str
    section_path: str
    content: str
    chunk_index: int


@dataclass
class HelpDoc:
    doc_id: str
    title: str
    summary: str
    tags: list[str]
    keywords: list[str]
    order: int
    updated: str
    content: str
    content_hash: str
    parents: list[ParentChunk] = field(default_factory=list)
    chunks: list[ChildChunk] = field(default_factory=list)


def parse_frontmatter(raw: str) -> tuple[dict, str]:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    meta: dict[str, object] = {}
    if not text.startswith("---"):
        return meta, text
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return meta, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return meta, text
    for line in lines[1:end]:
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k in ("tags", "keywords"):
            meta[k] = [x.strip() for x in re.split(r"[,，]", v) if x.strip()]
        elif k == "order":
            try:
                meta[k] = int(v)
            except ValueError:
                pass
        else:
            meta[k] = v
    body = "\n".join(lines[end + 1 :]).lstrip("\n")
    return meta, body


def _update_fence(line: str, in_fence: bool) -> bool:
    s = line.strip()
    if s.startswith("```") or s.startswith("~~~"):
        return not in_fence
    return in_fence


def _split_by_heading(lines: list[str], levels: tuple[int, ...]) -> list[tuple[str | None, list[str]]]:
    """按指定级别标题切段，返回 [(heading_text|None, body_lines_without_heading)]。"""
    sections: list[tuple[str | None, list[str]]] = []
    cur_title: str | None = None
    cur_lines: list[str] = []
    in_fence = False
    for ln in lines:
        in_fence = _update_fence(ln, in_fence)
        m = None if in_fence else HEADING_RE.match(ln)
        if m and len(m.group(1)) in levels:
            sections.append((cur_title, cur_lines))
            cur_title = m.group(2).strip()
            cur_lines = []
        else:
            cur_lines.append(ln)
    sections.append((cur_title, cur_lines))
    return sections


def _hard_split(text: str, max_chars: int, overlap: int = 80) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    out: list[str] = []
    step = max(1, max_chars - overlap)
    i = 0
    while i < len(text):
        piece = text[i : i + max_chars].strip()
        if piece:
            out.append(piece)
        if i + max_chars >= len(text):
            break
        i += step
    return out


def _group_paragraphs(text: str, max_chars: int, target_chars: int | None = None) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    groups: list[str] = []
    cur: list[str] = []
    cur_len = 0
    target = target_chars or max_chars
    for p in paras:
        add = len(p) + (2 if cur else 0)
        if cur and cur_len + add > max_chars:
            groups.append("\n\n".join(cur))
            cur, cur_len = [], 0
        cur.append(p)
        cur_len += add
        if cur_len >= target and cur_len >= max_chars * 0.6:
            groups.append("\n\n".join(cur))
            cur, cur_len = [], 0
    if cur:
        groups.append("\n\n".join(cur))
    # 处理超长单段
    out: list[str] = []
    for g in groups:
        if len(g) <= max_chars:
            out.append(g)
        else:
            out.extend(_hard_split(g, max_chars))
    return out


def _strip_leading_h1(lines: list[str]) -> list[str]:
    for i, ln in enumerate(lines):
        if ln.strip() == "":
            continue
        if re.match(r"^#\s+", ln):
            return lines[:i] + lines[i + 1 :]
        break
    return lines


def _make_id(*parts: str) -> str:
    return str(uuid.uuid5(UUID_NAMESPACE, "surveystar:help:" + ":".join(parts)))


def split_document(slug: str, raw: str) -> HelpDoc:
    meta, body = parse_frontmatter(raw)
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    lines = body.split("\n")

    # 提取 H1 标题
    h1_title = ""
    for ln in lines:
        m = HEADING_RE.match(ln)
        if m and len(m.group(1)) == 1:
            h1_title = m.group(2).strip()
            break
    title = str(meta.get("title") or h1_title or slug)
    summary = str(meta.get("summary") or "")
    tags = meta.get("tags") if isinstance(meta.get("tags"), list) else []
    keywords = meta.get("keywords") if isinstance(meta.get("keywords"), list) else []
    order = meta.get("order") if isinstance(meta.get("order"), int) else 999
    updated = str(meta.get("updated") or "")

    content_hash = hashlib.sha256(raw.replace("\r\n", "\n").encode("utf-8")).hexdigest()
    doc = HelpDoc(
        doc_id=slug,
        title=title,
        summary=summary,
        tags=list(tags),
        keywords=list(keywords),
        order=order,
        updated=updated,
        content=body,
        content_hash=content_hash,
    )

    work_lines = _strip_leading_h1(lines)
    h2_sections = _split_by_heading(work_lines, (2,))

    for h2_title, section_lines in h2_sections:
        section_body = "\n".join(section_lines).strip()
        if not section_body and h2_title is None:
            continue
        base_path = f"{title} > {h2_title or '概述'}"
        section_text = (
            f"## {h2_title}\n{section_body}" if h2_title else section_body
        ).strip()
        if not section_text:
            continue

        parent_pieces = _group_paragraphs(
            section_text, settings.parent_max_chars, settings.parent_target_chars
        ) or [section_text]
        parent_ids: list[str] = []
        for k, piece in enumerate(parent_pieces, start=1):
            path = base_path if len(parent_pieces) == 1 else f"{base_path}（第 {k} 段）"
            pid = _make_id(slug, "parent", path)
            parent_ids.append(pid)
            doc.parents.append(
                ParentChunk(
                    parent_id=pid,
                    doc_id=slug,
                    doc_title=title,
                    section_path=path,
                    content=piece,
                )
            )

        # 子块：在 H2 section 内按 H3/H4 再切
        subsections = _split_by_heading(section_lines, (3, 4))
        chunk_index = 0
        for sub_title, sub_lines in subsections:
            sub_content = "\n".join(sub_lines).strip()
            if sub_title:
                sub_content = f"{sub_title}\n{sub_content}".strip()
            if not sub_content:
                continue
            path = f"{base_path} > {sub_title}" if sub_title else base_path
            pieces: list[str] = []
            if len(sub_content) <= settings.chunk_max_chars:
                pieces = [sub_content]
            else:
                pieces = _group_paragraphs(sub_content, settings.chunk_max_chars) or [sub_content]
            for piece in pieces:
                chunk_index += 1
                # 关联到包含它的父块（找不到则取第一个父块）
                parent_id = parent_ids[0]
                probe = piece[:40]
                for pid, ppiece in zip(parent_ids, parent_pieces):
                    if probe and probe in ppiece:
                        parent_id = pid
                        break
                cid = _make_id(slug, "chunk", path, str(chunk_index))
                doc.chunks.append(
                    ChildChunk(
                        chunk_id=cid,
                        parent_id=parent_id,
                        doc_id=slug,
                        doc_title=title,
                        section_path=path,
                        content=piece,
                        chunk_index=chunk_index,
                    )
                )
    return doc


def load_help_docs(help_dir: Path) -> list[HelpDoc]:
    docs: list[HelpDoc] = []
    if not help_dir.exists():
        return docs
    for path in sorted(help_dir.glob("*.md")):
        if path.name.lower() == "readme.md" or path.name.startswith("_"):
            continue
        try:
            raw = path.read_text(encoding="utf-8")
        except Exception:  # noqa: BLE001
            continue
        docs.append(split_document(path.stem, raw))
    return docs
