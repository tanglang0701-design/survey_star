from mcp.server.fastmcp import Context, FastMCP

from survey_mcp.auth import ToolError
from survey_mcp.client import api_request
from survey_mcp.config import GUIDE_TOPICS, GUIDES_DIR, SURVEY_WEB_BASE


def read_guide(topic: str) -> str:
    name = (topic or "").strip()
    if name not in GUIDE_TOPICS:
        raise ToolError(f"未知指南主题「{topic}」；可选：{'、'.join(GUIDE_TOPICS)}")
    path = GUIDES_DIR / f"{name}.md"
    if not path.exists():
        raise ToolError(f"指南文件缺失：{name}.md")
    return path.read_text(encoding="utf-8")


def summarize_survey(data: dict) -> dict:
    result = dict(data or {})
    result.pop("html_content", None)
    slug = result.get("slug")
    if slug and result.get("status") == "published":
        result["public_url"] = f"{SURVEY_WEB_BASE}/f/{slug}"
    return result


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    async def get_me(ctx: Context) -> dict:
        """获取当前 API Token 对应的用户信息，用于验证 Token 是否有效。"""
        return await api_request(ctx, "GET", "/api/v1/auth/me")

    @mcp.tool()
    async def list_surveys(
        ctx: Context,
        page: int = 1,
        page_size: int = 20,
        keyword: str | None = None,
        type: str | None = None,
        status: str | None = None,
    ) -> dict:
        """分页列出当前用户的问卷、考试和网页。

        参数：
        - type：normal（普通问卷）/ exam（考试）/ webpage（网页），不传为全部；
        - status：draft（草稿）/ published（已发布）/ closed（已关闭）；
        - keyword：按标题模糊搜索；
        - page_size：每页数量，默认 20，最大 100。
        已发布条目的返回值包含 public_url 分享链接。
        """
        params: dict = {"page": page, "page_size": page_size}
        if keyword:
            params["keyword"] = keyword
        if type:
            params["type"] = type
        if status:
            params["status"] = status
        data = await api_request(ctx, "GET", "/api/v1/surveys", params=params)
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            data = {**data, "items": [summarize_survey(item) for item in data["items"]]}
        return data

    @mcp.tool()
    async def get_survey(ctx: Context, survey_id: int) -> dict:
        """获取问卷/考试/网页的完整详情与题目（含题目、选项 ID，编辑前先调用）。

        - 网页类型不返回 HTML 正文，请用 get_webpage_html 读取；
        - 返回值包含 has_responses / used_ids，提示已有答卷时的编辑限制；
        - 已发布时包含 public_url 分享链接。
        """
        detail = await api_request(ctx, "GET", f"/api/v1/surveys/{survey_id}")
        return summarize_survey(detail)

    @mcp.tool()
    async def publish_survey(ctx: Context, survey_id: int) -> dict:
        """发布问卷/考试/网页，返回 public_url 分享链接。

        调用前必须让用户明确确认发布；平台会在发布时做完整校验（不通过会返回原因）。
        考试/问卷发布后仍可编辑，但已有答卷后题目只能隐藏不能删除、不能改题型。
        """
        detail = await api_request(ctx, "POST", f"/api/v1/surveys/{survey_id}/publish")
        return summarize_survey(detail)

    @mcp.tool()
    async def close_survey(ctx: Context, survey_id: int) -> dict:
        """关闭已发布的问卷/考试/网页，关闭后不可再提交访问；关闭前必须让用户确认。"""
        detail = await api_request(ctx, "POST", f"/api/v1/surveys/{survey_id}/close")
        return summarize_survey(detail)

    @mcp.tool()
    async def reopen_survey(ctx: Context, survey_id: int) -> dict:
        """重新发布已关闭的问卷/考试/网页；调用前必须让用户确认。"""
        detail = await api_request(ctx, "POST", f"/api/v1/surveys/{survey_id}/reopen")
        return summarize_survey(detail)

    @mcp.tool()
    async def duplicate_survey(ctx: Context, survey_id: int) -> dict:
        """复制一份问卷/考试/网页为新的草稿（选项 ID 重新生成，网页同步复制 HTML）。"""
        detail = await api_request(ctx, "POST", f"/api/v1/surveys/{survey_id}/duplicate")
        return summarize_survey(detail)

    @mcp.tool()
    async def get_ai_points(
        ctx: Context,
        page: int = 1,
        page_size: int = 10,
    ) -> dict:
        """查看当前用户的 AI 点数余额与最近变动流水（只读）。"""
        account = await api_request(ctx, "GET", "/api/v1/ai-points/account")
        transactions = await api_request(
            ctx,
            "GET",
            "/api/v1/ai-points/transactions",
            params={"page": page, "page_size": page_size},
        )
        return {"account": account, "transactions": transactions}

    @mcp.tool()
    async def get_guide(topic: str) -> str:
        """按需获取平台详细规范/操作手册（Markdown 文本）。

        常见任务可直接按工具参数说明（含题型速查与示例）和已加载的 Skill 完成，
        不需要先调用本工具；遇到复杂题型、不确定字段、校验失败，或需要完整流程、
        模板与更多示例时再调用。
        topic 可选：
        - usage：平台操作手册、全部工具参数说明、流程与错误处理；
        - question-types：普通问卷 15 种题型详版字段说明、JSON/JSONL 示例与模板；
        - exam：考试题型详版、分值/答案/解析/填空规则、设置项、阅卷与重算示例；
        - webpage：网页单文件 HTML 完整规范、CDN/沙箱/安全红线、ECharts 示例与模板说明；
        - report：AI 分析报告流程、7 节结构详版、统计口径、隐私要求与 Markdown 模板。
        """
        return read_guide(topic)
