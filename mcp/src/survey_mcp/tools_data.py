from mcp.server.fastmcp import Context, FastMCP

from survey_mcp.auth import ToolError
from survey_mcp.client import api_request


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    async def get_stats(ctx: Context, survey_id: int) -> dict:
        """获取问卷/考试的频次分析汇总统计（只读）。

        返回各题统计：单选/下拉/判断各选项票数与占比、多选各选项票数与占比、
        排序平均排名、NPS 分布与 NPS 值、文本答案列表（最近最多 200 条）与总数、
        矩阵/表格统计；考试还包含平均分/最高最低分/及格率（仅设及格线时）/
        分数分布/待阅卷数与各题正确率。网页类型没有统计。
        """
        return await api_request(ctx, "GET", f"/api/v1/surveys/{survey_id}/stats")

    @mcp.tool()
    async def list_responses(
        ctx: Context,
        survey_id: int,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        include_answers: bool = False,
        anonymize: bool = True,
    ) -> dict:
        """分页获取答卷列表（只读）。

        - 默认返回摘要（状态、得分、是否及格等）；
        - include_answers=true 时返回每份答卷的逐题答案（原始 value 与可读 display），
          用于分页获取原始答卷数据；默认匿名（不返回答卷 ID），anonymize=false 时返回 ID；
        - status 可选 submitted / grading / graded / expired；
        - page_size 默认 20，最大 100。
        答卷与文本可能包含个人信息（如姓名、学号），不要外传或写入公开内容；
        生成报告请优先使用 get_report_data，不要逐页拉全量。
        """
        params: dict = {"page": page, "page_size": page_size}
        if status:
            params["status"] = status
        if include_answers:
            params["anonymize"] = anonymize
            return await api_request(
                ctx, "GET", f"/api/v1/surveys/{survey_id}/responses/raw", params=params
            )
        return await api_request(
            ctx, "GET", f"/api/v1/surveys/{survey_id}/responses", params=params
        )

    @mcp.tool()
    async def get_response(ctx: Context, survey_id: int, response_id: int) -> dict:
        """查看单份答卷详情：逐题答案、得分、正确答案、解析与评语（只读）。

        response_id 可先用 list_responses 获取。答卷可能包含姓名/学号等个人信息，
        仅用于当前用户的分析或阅卷，不要外传。
        """
        return await api_request(
            ctx, "GET", f"/api/v1/surveys/{survey_id}/responses/{response_id}"
        )

    @mcp.tool()
    async def grade_response(
        ctx: Context,
        survey_id: int,
        response_id: int,
        grades: list[dict],
    ) -> dict:
        """对考试的主观简答题（essay）进行人工阅卷打分。

        grades 数组每项：{"question_id": 题目ID, "score": 得分, "comment": "评语（可选）"}；
        score 必须在 0 到该题满分之间；仅支持 essay 题型。
        提交后后端自动重算总分、及格状态与答卷状态（完全阅卷后变为 graded）。
        教师/阅卷场景应先 get_response 查看学生答案与题目满分，再调用本工具。
        """
        if not isinstance(grades, list) or not grades:
            raise ToolError("grades 必须是非空数组，例如 [{\"question_id\": 12, \"score\": 4, \"comment\": \"不错\"}]")
        for idx, item in enumerate(grades):
            if not isinstance(item, dict) or "question_id" not in item or "score" not in item:
                raise ToolError(f"grades[{idx}] 必须包含 question_id 与 score")
        return await api_request(
            ctx,
            "POST",
            f"/api/v1/surveys/{survey_id}/responses/{response_id}/grade",
            json={"grades": grades},
        )

    @mcp.tool()
    async def export_responses(
        ctx: Context,
        survey_id: int,
        format: str = "xlsx",
    ) -> dict:
        """生成答卷导出的短期下载链接（5 分钟有效），返回 download_url 给用户下载。

        format 可选 xlsx 或 csv；链接只读、过期失效。
        不要把文件内容读入对话；用户需要拿到 Excel/CSV 文件时调用本工具并把链接给用户。
        网页类型没有答卷，无法导出。
        """
        fmt = (format or "xlsx").lower()
        if fmt not in ("xlsx", "csv"):
            raise ToolError("format 只能是 xlsx 或 csv")
        return await api_request(
            ctx,
            "POST",
            f"/api/v1/surveys/{survey_id}/export-links",
            json={"format": fmt},
            timeout=30.0,
        )
