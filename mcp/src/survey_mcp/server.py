import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from survey_mcp import tools_common, tools_data, tools_report, tools_survey, tools_webpage
from survey_mcp.config import (
    LOG_LEVEL,
    MCP_ALLOWED_HOSTS,
    MCP_ALLOWED_ORIGINS,
    MCP_HOST,
    MCP_PATH,
    MCP_PORT,
)

INSTRUCTIONS = """你是 surveyStar 问卷平台的助手，支持普通问卷、考试、网页和数据分析报告。
常见任务可直接按本说明、工具参数描述（含题型速查与示例）以及已加载的 Skill 完成；需要更详细的操作手册、完整规范或模板时，再按需调用 get_guide(topic)（topic 可选 usage / question-types / exam / webpage / report）。

通用规则：
1. 创建/修改前，先把标题、类型、题目和关键设置向用户确认；不要自行发布。
2. 发布、关闭、重新发布前必须让用户明确确认；把工具返回的 public_url 告知用户。
3. 只操作当前用户自己的内容；遇到 404/403 如实告知，不要猜测。
4. 不提供删除工具；用户需要删除时引导到网页端。
5. 原始答卷可能含个人信息，不要外传，不要写入公开内容。
6. Token 无效（401）时，引导用户到个人中心 → API Token 页面重新生成。
7. 问卷、考试和网页都支持编辑：改基本信息/设置用 update_survey，改题目用 save_design，改网页用 save_webpage_html。

普通问卷与考试题目：
8. 常见题型直接按 create_survey / save_design 的工具参数说明（含题型速查与示例）生成，不必先调用 get_guide；遇到复杂题型（矩阵、表格下拉、考试多空填空等）、不确定字段或校验失败时，再调用 get_guide(topic="question-types")（普通问卷）或 topic="exam"（考试）查看详版。题目可用 questions 数组或 questions_jsonl。
9. 创建后先复述题目供用户确认。
10. 已有答卷后只能隐藏题目/选项，不能删除或改题型；修改前先 get_survey 获取题目与选项 ID，save_design 时原样回传保留项的 ID。
11. 考试计分题必须设置 score 和正确答案；填空题各空分值之和等于题目分值；解析写在 analysis。
12. 基础信息题（text_input/dropdown/textarea）不设分值、不设答案。
13. 修改分值/答案/及格线会重算历史成绩，操作前提醒用户。
14. 阅卷只针对 essay 题，使用 grade_response 提交分数与评语；提交后后端自动重算。

网页：
15. 生成或修改网页前先确认用途、风格和内容；核心规范如下，需要模板或完整规范时再调用 get_guide(topic="webpage")。
16. 网页是单个完整 HTML（≤1MB），移动端优先；JS/CSS 优先使用阿里云 CDN https://g.alicdn.com/ 且固定版本号，禁止 @latest、无版本路径和 http://；其他 CDN 需用户确认。
17. 严禁恶意或攻击性代码：禁止钓鱼、伪造平台登录界面、窃取凭据、挖矿、混淆脚本、恶意跳转、自动弹窗/强制下载、收集用户输入发往第三方；网页只做展示与跳转，收集数据请改用普通问卷。
18. 网页运行在无 same-origin 的沙箱 iframe：禁止依赖 cookie/localStorage/sessionStorage/window.parent；链接使用完整 https URL。
19. 发布前让用户预览；网页发布后仍可修改 HTML。

数据分析与 AI 报告：
20. 取数优先 get_stats（频次分析）+ cross_tabulate（交叉分析）+ get_report_data（统计+交叉表+抽样文本+口径说明），不要逐页拉全量原始答卷；确需核对明细再用 list_responses(include_answers=true) 或 list_text_answers 分页读取；需要完整报告规范或模板时再调用 get_guide(topic="report")。
21. 报告按固定 7 节输出：执行摘要、样本与方法、关键指标、分题洞察（频次分析）、交叉分析、开放题主题、结论与建议；必须写明样本量、时间范围、文本是否为抽样及抽样数量、多选题百分比口径、交叉分析口径（同时作答两题的答卷）与局限性。
22. 报告保存本地可直接输出 Markdown；发布为网页或对外公开前必须让用户确认，并去除/脱敏个人信息。"""


def create_mcp() -> FastMCP:
    server = FastMCP(
        "surveystar",
        instructions=INSTRUCTIONS,
        streamable_http_path=MCP_PATH,
        transport_security=TransportSecuritySettings(
            allowed_hosts=MCP_ALLOWED_HOSTS,
            allowed_origins=MCP_ALLOWED_ORIGINS,
        ),
    )
    tools_common.register(server)
    tools_survey.register(server)
    tools_webpage.register(server)
    tools_data.register(server)
    tools_report.register(server)
    return server


mcp = create_mcp()


async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


def create_app():
    application = mcp.streamable_http_app()
    application.routes.insert(0, Route("/health", health))
    return application


app = create_app()


def main() -> None:
    uvicorn.run(app, host=MCP_HOST, port=MCP_PORT, log_level=LOG_LEVEL)


if __name__ == "__main__":
    main()
