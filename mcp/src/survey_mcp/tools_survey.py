from typing import Any

from mcp.server.fastmcp import Context, FastMCP

from survey_mcp.auth import ToolError
from survey_mcp.client import api_request
from survey_mcp.convert import convert_questions, resolve_questions
from survey_mcp.tools_common import summarize_survey


def _guide_topic(survey_type: str) -> str:
    return "exam" if survey_type == "exam" else "question-types"


def _with_guide_hint(exc: ToolError, survey_type: str) -> ToolError:
    return ToolError(f"{exc}（可调用 get_guide(topic=\"{_guide_topic(survey_type)}\") 查看完整题目格式）")


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    async def create_survey(
        ctx: Context,
        type: str,
        title: str,
        description: str = "",
        settings: dict | None = None,
        questions: list[dict] | None = None,
        questions_jsonl: str | None = None,
    ) -> dict:
        """创建普通问卷（normal）或考试（exam）草稿并写入题目（不会自动发布）。

        创建前必须让用户确认标题、题型、题目与关键设置；创建后先复述题目供用户确认。
        常见题型可直接按下方速查生成；遇到复杂题型、不确定字段或校验失败时，
        可再调用 get_guide(topic="question-types")（普通问卷）或 topic="exam"（考试）查看详版。

        题目支持两种格式（二选一）：
        - questions：题目对象 JSON 数组；
        - questions_jsonl：JSONL 文本，每行一个题目对象，空行与 # 注释忽略。

        通用字段：type、title、description、required、is_hidden、id（仅编辑已有题目时传）、
        score（考试计分题）、answer / correct_answer（考试答案）、analysis（考试解析）。
        选项/行列可写字符串数组，或 {id?, label, is_hidden?} 对象数组（编辑已有题目时保留 id）。

        普通问卷题型（15 种）：
        - single_choice / multi_choice / dropdown / ranking：options
        - fill_blank：max_length（默认 500）、placeholder
        - textarea：max_length（默认 2000）、placeholder
        - nps：min_label、max_label
        - datetime：mode（date / time / datetime）、min、max
        - matrix_fill：rows、columns
        - matrix_single / matrix_multi：rows、options
        - table_fill：rows、columns
        - table_dropdown：rows、columns（每列 {"label": "...", "options": [...]}）
        - page_break：无字段；paragraph：description 放说明内容

        考试题型（8 种）：
        - 计分题：single_choice / multi_choice / dropdown（score + options + 答案）；
          true_false（score + answer: true/false）；
          fill_blank（blanks: [{"answer": "...", "match": "exact|contains", "ignore_case": false, "score": 5}]，
          各空 score 之和等于题目 score，未传 score 时自动取和；不使用 correct_answer）；
          essay（score 满分 + analysis 评分参考，人工阅卷）
        - 基础信息题（不计分，不设 score/answer/analysis）：text_input、dropdown（需 options）、textarea
        - 选择题答案简写：answer 填正确选项文本（single_choice: "2"；multi_choice: ["A","C"]），
          也可在选项对象上标 "correct": true；需要精确控制或选项文案重复时用
          correct_answer: {"answer": "选项ID"}（多选为 ID 数组）。

        示例（普通）：{"type":"single_choice","title":"部门","required":true,"options":["研发","产品"]}
        示例（考试）：{"type":"single_choice","title":"1+1=?","score":10,"options":["1","2","3"],"answer":"2"}

        settings：
        - 普通问卷：{"submit_text": "感谢您的参与！"}；
        - 考试：{"duration_minutes": 0, "pass_score": 0, "shuffle_questions": false,
          "shuffle_options": false, "show_score": true, "show_answer": true}。
        网页类型请改用 create_webpage。
        """
        if type not in ("normal", "exam"):
            raise ToolError("create_survey 的 type 只能是 normal（普通问卷）或 exam（考试）；网页请用 create_webpage")
        try:
            resolved = resolve_questions(questions, questions_jsonl, required=True)
            converted = convert_questions(resolved or [], type)
        except ToolError as exc:
            raise _with_guide_hint(exc, type) from exc

        created = await api_request(
            ctx, "POST", "/api/v1/surveys", json={"type": type, "title": title}
        )
        survey_id = created["id"]
        detail = created
        update_payload: dict[str, Any] = {}
        if description:
            update_payload["description"] = description
        if settings is not None:
            update_payload["settings"] = settings
        if update_payload:
            try:
                detail = await api_request(
                    ctx, "PUT", f"/api/v1/surveys/{survey_id}", json=update_payload
                )
            except ToolError as exc:
                raise ToolError(f"问卷草稿已创建（id={survey_id}），但说明/设置保存失败：{exc}") from exc
        try:
            detail = await api_request(
                ctx,
                "PUT",
                f"/api/v1/surveys/{survey_id}/design",
                json={"questions": converted},
            )
        except ToolError as exc:
            raise ToolError(
                f"问卷草稿已创建（id={survey_id}），但题目保存失败：{_with_guide_hint(exc, type)}"
            ) from exc
        return summarize_survey(detail)

    @mcp.tool()
    async def update_survey(
        ctx: Context,
        survey_id: int,
        title: str | None = None,
        description: str | None = None,
        settings: dict | None = None,
    ) -> dict:
        """修改问卷/考试的标题、说明或设置（不修改题目；改题目用 save_design）。

        只传需要修改的字段。考试 settings 字段：duration_minutes（0-600，0 不限时）、
        pass_score（0 表示不设及格线）、shuffle_questions、shuffle_options、
        show_score、show_answer。
        注意：修改考试分值/答案/及格线会触发后端重算已有答卷；修改设置前请提醒用户。
        """
        payload: dict[str, Any] = {}
        if title is not None:
            payload["title"] = title
        if description is not None:
            payload["description"] = description
        if settings is not None:
            payload["settings"] = settings
        if not payload:
            return {"message": "没有需要修改的字段"}
        detail = await api_request(
            ctx, "PUT", f"/api/v1/surveys/{survey_id}", json=payload
        )
        return summarize_survey(detail)

    @mcp.tool()
    async def save_design(
        ctx: Context,
        survey_id: int,
        questions: list[dict] | None = None,
        questions_jsonl: str | None = None,
    ) -> dict:
        """全量替换问卷/考试的题目结构（不是增量修改，必须回传全部要保留的题目）。

        题目格式与 create_survey 工具说明中的「题型速查与示例」完全一致。
        修改前先调用 get_survey 获取现有题目与选项 ID；保留的题目/选项必须原样回传 id，
        新增题目不要传 id。复杂题型、不确定字段或校验失败时，可再调用
        get_guide(topic="question-types") 或 topic="exam" 查看详版。

        已有答卷时的限制（后端强制校验）：只能把题目/选项设为 is_hidden: true 隐藏，
        不能删除题目、不能修改题型、不能删除已被作答的选项/行列；新增题目只影响后续答卷。
        网页类型请使用 save_webpage_html。
        """
        current = await api_request(ctx, "GET", f"/api/v1/surveys/{survey_id}")
        survey_type = current.get("type")
        if survey_type == "webpage":
            raise ToolError("网页类型请使用 save_webpage_html 保存 HTML，不能使用 save_design")
        try:
            resolved = resolve_questions(questions, questions_jsonl, required=True)
            converted = convert_questions(resolved or [], survey_type)
        except ToolError as exc:
            raise _with_guide_hint(exc, survey_type) from exc
        try:
            detail = await api_request(
                ctx,
                "PUT",
                f"/api/v1/surveys/{survey_id}/design",
                json={"questions": converted},
            )
        except ToolError as exc:
            raise _with_guide_hint(exc, survey_type) from exc
        return summarize_survey(detail)
