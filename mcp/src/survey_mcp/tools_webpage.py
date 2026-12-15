import re
from typing import Any

from mcp.server.fastmcp import Context, FastMCP

from survey_mcp.auth import ToolError
from survey_mcp.client import api_request
from survey_mcp.tools_common import summarize_survey

TAG_RE = re.compile(r"<(script|link|img|iframe|a)\b[^>]*>", re.IGNORECASE)
ATTR_RE = re.compile(
    r"""([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))"""
)
SANDBOX_PATTERNS = (
    (r"localStorage\b", "localStorage"),
    (r"sessionStorage\b", "sessionStorage"),
    (r"document\.cookie\b", "document.cookie"),
    (r"window\.parent\b", "window.parent"),
    (r"window\.top\b", "window.top"),
)


def check_html_warnings(html: str) -> list[str]:
    """对网页 HTML 做轻量静态检查，返回提示列表（只提示、不阻塞保存）。"""
    if not html or not html.strip():
        return []
    warnings: list[str] = []

    def add(message: str) -> None:
        if message not in warnings:
            warnings.append(message)

    for tag_match in TAG_RE.finditer(html):
        tag_name = tag_match.group(1).lower()
        tag_text = tag_match.group(0)
        attrs = {
            m.group(1).lower(): (m.group(2) or m.group(3) or m.group(4) or "")
            for m in ATTR_RE.finditer(tag_text)
        }
        for attr in ("src", "href"):
            url = (attrs.get(attr) or "").strip()
            if not url:
                continue
            low = url.lower()
            if low.startswith("http://"):
                add(f"检测到 http:// 资源（{url}），请改用 https://")
            if "@latest" in low or re.search(r"/latest(?:/|$|\?)", low):
                add(f"资源 URL 含 latest 版本（{url}），请固定具体版本号")
            is_external_resource = (tag_name == "script" and attr == "src") or (
                tag_name == "link" and attr == "href"
            )
            if is_external_resource and (low.startswith("http://") or low.startswith("https://")):
                host = re.sub(r"^https?://", "", low).split("/")[0]
                if host and host != "g.alicdn.com":
                    add(f"外链 JS/CSS 不是阿里云 CDN（{url}），其他 CDN 需经用户确认")
                elif host == "g.alicdn.com":
                    rest = low.split("://", 1)[-1]
                    path_part = rest.split("/", 1)[1] if "/" in rest else ""
                    has_version = any(ch.isdigit() for ch in path_part.split("?")[0])
                    if not has_version:
                        add(f"资源 URL 疑似缺少具体版本号（{url}），请固定版本号")

    if re.search(r"url\(\s*['\"]?http://", html, re.IGNORECASE):
        add("CSS 中存在 http:// 资源，请改用 https://")

    for pattern, label in SANDBOX_PATTERNS:
        if re.search(pattern, html):
            add(f"检测到 {label}：网页运行在无 same-origin 的沙箱 iframe 中，该用法不可用")

    if re.search(r"<form\b", html, re.IGNORECASE):
        add("检测到 <form> 表单：网页类型没有答卷存储，收集数据请改用普通问卷或考试")

    if re.search(r"\beval\s*\(", html) and re.search(r"\batob\s*\(", html):
        add("检测到疑似混淆脚本（eval + atob 组合），请人工确认，禁止恶意或混淆代码")
    if re.search(r"new\s+Function\s*\(", html):
        add("检测到 new Function 动态执行代码，请人工确认")
    if re.search(r"document\.write\s*\(", html):
        add("检测到 document.write，请人工确认")
    if re.search(r"createElement\s*\(\s*['\"]script['\"]\s*\)", html):
        add("检测到动态注入 script，请确认来源可信")
    return warnings


def _page_summary(page: dict | None) -> dict | None:
    if not isinstance(page, dict):
        return None
    return {
        k: page.get(k)
        for k in ("char_count", "byte_size", "max_bytes", "updated_at")
        if k in page
    }


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    async def create_webpage(
        ctx: Context,
        title: str,
        html: str = "",
        description: str = "",
    ) -> dict:
        """创建网页类型草稿（展示型页面，不含问卷/答卷），可同时保存整份 HTML。

        直接按下方核心约定生成即可；需要完整规范、ECharts 示例或模板时再调用 get_guide(topic="webpage")。
        核心约定：
        - 单个完整 HTML（含 <!DOCTYPE html>、html/head/body），≤1MB，移动端 viewport；
        - JS/CSS 优先阿里云 CDN https://g.alicdn.com/ 且固定版本号，禁止 http://、@latest、未知 CDN；
        - 禁止恶意攻击/钓鱼/伪造平台登录界面/挖矿/混淆脚本/自动弹窗跳转/收集用户输入发往第三方；
        - 沙箱无 same-origin，不能依赖 cookie/localStorage/sessionStorage/window.parent；
        - 发布前必须让用户预览确认（发布用 publish_survey）。
        返回值附带 warnings（静态检查提示，只提示不阻塞）；有警告时请先修正再让用户确认。
        """
        created = await api_request(
            ctx, "POST", "/api/v1/surveys", json={"type": "webpage", "title": title}
        )
        survey_id = created["id"]
        detail = created
        if description:
            try:
                detail = await api_request(
                    ctx, "PUT", f"/api/v1/surveys/{survey_id}", json={"description": description}
                )
            except ToolError as exc:
                raise ToolError(f"网页草稿已创建（id={survey_id}），但说明保存失败：{exc}") from exc
        page_payload = None
        warnings = check_html_warnings(html)
        if html:
            try:
                page_payload = await api_request(
                    ctx, "PUT", f"/api/v1/surveys/{survey_id}/page", json={"html": html}
                )
            except ToolError as exc:
                raise ToolError(f"网页草稿已创建（id={survey_id}），但 HTML 保存失败：{exc}") from exc
        result = summarize_survey(detail)
        result["page"] = _page_summary(page_payload)
        result["warnings"] = warnings
        return result

    @mcp.tool()
    async def get_webpage_html(ctx: Context, survey_id: int) -> dict:
        """读取网页类型的整份 HTML 内容，以及字符数、字节数、1MB 上限与更新时间。"""
        return await api_request(ctx, "GET", f"/api/v1/surveys/{survey_id}/page")

    @mcp.tool()
    async def save_webpage_html(ctx: Context, survey_id: int, html: str) -> dict:
        """保存网页类型的整份 HTML 内容（≤1MB，超出会被后端拒绝）。

        修改前先调用 get_webpage_html 读取现有内容；核心规范：单个完整 HTML（≤1MB）、
        JS/CSS 优先 https://g.alicdn.com/ 且固定版本、禁止 http:// 与恶意代码、
        沙箱无 same-origin（禁 cookie/localStorage/sessionStorage/window.parent）。
        需要完整规范或模板时再调用 get_guide(topic="webpage")。
        返回值附带 warnings 静态检查提示；发布前需让用户预览确认。
        """
        page_payload: dict[str, Any] = await api_request(
            ctx, "PUT", f"/api/v1/surveys/{survey_id}/page", json={"html": html}
        )
        result = dict(page_payload)
        result["warnings"] = check_html_warnings(html)
        return result
