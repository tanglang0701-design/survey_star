from mcp.server.fastmcp import Context, FastMCP

from survey_mcp.client import api_request


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    async def cross_tabulate(
        ctx: Context,
        survey_id: int,
        row_question_id: int,
        col_question_id: int,
    ) -> dict:
        """对两道选择题做交叉分析（例如“部门 × 满意度”）。

        支持题型：single_choice、multi_choice、dropdown、true_false（普通问卷与考试均可）。
        先用 get_survey 获取题目 ID。只统计同时作答两道题的有效答卷（base）；
        多选题参与时一份答卷可命中多个选项，各格之和可能大于 base，百分比可能超过 100%。
        返回每行选项的计数、row_percent（行内占比）、col_percent（列内占比）与口径 notes。
        """
        return await api_request(
            ctx,
            "GET",
            f"/api/v1/surveys/{survey_id}/cross-tab",
            params={
                "row_question_id": row_question_id,
                "col_question_id": col_question_id,
            },
        )

    @mcp.tool()
    async def list_text_answers(
        ctx: Context,
        survey_id: int,
        question_id: int,
        page: int = 1,
        page_size: int = 50,
        status: str | None = None,
    ) -> dict:
        """分页获取指定文本类题目的全部回答，按提交时间倒序。

        支持题型：fill_blank（填空，考试多空会拼接为“空1：…；空2：…”）、
        textarea（多行文本）、text_input（单行文本）、essay（简答）、datetime（日期）。
        page_size 默认 50，最大 200。返回每条的样本序号 no、提交时间、text 文本、
        以及（如有的）score/is_correct/comment。
        文本可能含个人信息，不要外传；生成报告建议优先用 get_report_data 的抽样文本。
        """
        params: dict = {"page": page, "page_size": page_size}
        if status:
            params["status"] = status
        return await api_request(
            ctx,
            "GET",
            f"/api/v1/surveys/{survey_id}/questions/{question_id}/answers",
            params=params,
        )

    @mcp.tool()
    async def get_report_data(
        ctx: Context,
        survey_id: int,
        max_text_per_question: int = 50,
        cross_tabs: str | None = None,
    ) -> dict:
        """一次获取 AI 报告所需数据集（推荐生成报告时优先调用）。

        返回：
        - survey / questions：问卷基本信息与题目列表；
        - stats：频次分析汇总；
        - cross_tabs：交叉分析结果数组；
        - text_samples：各文本题的等距抽样文本（含 total/sampled/sampling）；
        - meta.notes：口径与局限性说明（必须写入报告）。

        参数：
        - max_text_per_question：每道文本题最多抽样多少条，默认 50，范围 1-200；
        - cross_tabs：可选，格式 "行题ID:列题ID,行题ID:列题ID"（最多 10 对），
          例如 "31:35,32:36"；题目 ID 可先用 get_survey 获取；仅支持选择题。
        报告按固定 7 节输出：执行摘要、样本与方法、关键指标、分题洞察（频次分析）、
        交叉分析、开放题主题、结论与建议；必须写明样本量、抽样情况、统计口径与局限性。
        需要完整报告规范或模板时再调用 get_guide(topic="report")；报告发布为网页前必须让用户确认。
        """
        params: dict = {"max_text_per_question": max_text_per_question}
        if cross_tabs:
            params["cross_tabs"] = cross_tabs
        return await api_request(
            ctx, "GET", f"/api/v1/surveys/{survey_id}/report-data", params=params
        )
