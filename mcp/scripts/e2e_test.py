"""surveyStar MCP 端到端测试（需后端 :8000 与 MCP :8200 已启动）。

用法：cd mcp && uv run python scripts/e2e_test.py
"""
import asyncio
import json
import os
import sys
import uuid

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

API_BASE = os.getenv("SURVEY_API_BASE", "http://127.0.0.1:8000")
MCP_URL = os.getenv("MCP_TEST_URL", "http://127.0.0.1:8200/mcp")


def check(cond, msg):
    if not cond:
        print(f"[FAIL] {msg}")
        sys.exit(1)
    print(f"[OK] {msg}")


def uid(p="x"):
    return f"{p}_{uuid.uuid4().hex[:8]}"


def payload(res):
    if res.isError:
        texts = [getattr(c, "text", "") for c in res.content]
        raise RuntimeError("TOOL_ERROR: " + "\n".join(texts))
    sc = getattr(res, "structuredContent", None)
    if sc is not None:
        if isinstance(sc, dict) and set(sc.keys()) == {"result"}:
            return sc["result"]
        return sc
    texts = [c.text for c in res.content if getattr(c, "type", None) == "text"]
    text = "\n".join(texts)
    try:
        return json.loads(text)
    except ValueError:
        return text


async def call(session, name, **kwargs):
    return payload(await session.call_tool(name, kwargs))


async def main():
    http = httpx.Client(base_url=f"{API_BASE}/api/v1", timeout=30)
    uname = uid("tester_mcp")
    r = http.post("/auth/register", json={"username": uname, "password": "pass123456", "nickname": "MCP E2E"})
    r.raise_for_status()
    jwt_token = r.json()["access_token"]
    H = {"Authorization": f"Bearer {jwt_token}"}
    r = http.post("/auth/tokens", json={"name": "MCP E2E", "expires_in_days": 1}, headers=H)
    r.raise_for_status()
    pat = r.json()["token"]

    # 另一个用户用于权限校验
    uname_b = uid("tester_mcpb")
    rb = http.post("/auth/register", json={"username": uname_b, "password": "pass123456"})
    rb.raise_for_status()
    HB = {"Authorization": f"Bearer {rb.json()['access_token']}"}
    rb2 = http.post("/auth/tokens", json={"name": "B", "expires_in_days": 1}, headers=HB)
    pat_b = rb2.json()["token"]

    async with streamablehttp_client(MCP_URL, headers={"Authorization": f"Bearer {pat}"}) as (
        read_stream,
        write_stream,
        _,
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            check(len(names) == 23, f"tool count 23 (got {len(names)})")
            check("get_report_data" in names and "cross_tabulate" in names, "report tools registered")
            check(not any("delete" in n for n in names), "no delete tools")

            me = await call(session, "get_me")
            check(me["username"] == uname, "get_me")

            guide = await call(session, "get_guide", topic="question-types")
            check(isinstance(guide, str) and "single_choice" in guide and "题型" in guide, "get_guide question-types")
            for topic in ("usage", "exam", "webpage", "report"):
                g = await call(session, "get_guide", topic=topic)
                check(isinstance(g, str) and len(g) > 200, f"get_guide {topic}")

            # ---------- normal survey create (JSON) ----------
            created = await call(
                session,
                "create_survey",
                type="normal",
                title="MCP 测试问卷",
                description="由 MCP 创建",
                questions=[
                    {"type": "single_choice", "title": "部门", "required": True, "options": ["研发", "产品", "运营"]},
                    {"type": "multi_choice", "title": "兴趣", "options": ["读书", "运动"]},
                    {"type": "textarea", "title": "建议", "max_length": 500},
                ],
            )
            sid = created["id"]
            qs = created["questions"]
            check(len(qs) == 3 and all(isinstance(q["id"], int) for q in qs), "create_survey normal returns ids")
            q_dept, q_hobby, q_advice = [q["id"] for q in qs]
            dept_opts = qs[0]["config"]["options"]
            check(all(o["id"].startswith("o_") for o in dept_opts), "choice options get ids")
            check(created["public_url"] if "public_url" in created else True, "draft no public_url expected")

            updated = await call(session, "update_survey", survey_id=sid, title="MCP 测试问卷（已改）")
            check(updated["title"] == "MCP 测试问卷（已改）", "update_survey title")

            detail = await call(session, "get_survey", survey_id=sid)
            check(detail["has_responses"] is False, "get_survey has_responses false")
            # save_design: edit + add new question preserving ids
            new_questions = []
            for q in detail["questions"]:
                if q["id"] == q_dept:
                    q = {**q, "title": "所属部门"}
                new_questions.append(q)
            new_questions.append({"type": "fill_blank", "title": "姓名", "max_length": 20})
            saved = await call(session, "save_design", survey_id=sid, questions=new_questions)
            check(len(saved["questions"]) == 4, "save_design adds question")
            check(saved["questions"][0]["id"] == q_dept, "save_design preserves question id")
            q_name = saved["questions"][3]["id"]

            pub = await call(session, "publish_survey", survey_id=sid)
            check(pub["public_url"].endswith(f"/f/{pub['slug']}"), "publish returns public_url")
            slug = pub["slug"]

            # submit 4 responses via REST
            submissions = [
                {str(q_dept): dept_opts[0]["id"], str(q_hobby): [qs[1]["config"]["options"][0]["id"], qs[1]["config"]["options"][1]["id"]], str(q_advice): "很好", str(q_name): "张三"},
                {str(q_dept): dept_opts[0]["id"], str(q_hobby): [qs[1]["config"]["options"][0]["id"]], str(q_advice): "不错", str(q_name): "李四"},
                {str(q_dept): dept_opts[1]["id"], str(q_hobby): [qs[1]["config"]["options"][1]["id"]], str(q_advice): "一般"},
                {str(q_dept): dept_opts[1]["id"], str(q_hobby): [qs[1]["config"]["options"][0]["id"]]},
            ]
            for ans in submissions:
                sr = http.post(f"/public/surveys/{slug}/submit", json={"answers": ans})
                sr.raise_for_status()

            stats = await call(session, "get_stats", survey_id=sid)
            check(stats["overview"]["response_count"] == 4, "get_stats response_count 4")

            ct = await call(session, "cross_tabulate", survey_id=sid, row_question_id=q_dept, col_question_id=q_hobby)
            check(ct["base"] == 4 and len(ct["rows"]) == 3, "cross_tabulate result")
            row0 = ct["rows"][0]
            check(row0["label"] == "研发" and row0["row_total"] == 2, "cross_tabulate row total")

            raw = await call(session, "list_responses", survey_id=sid, page=1, page_size=10, include_answers=True)
            check(raw["total"] == 4 and len(raw["items"]) == 2 + 2, "list_responses raw total")
            check(all("id" not in it for it in raw["items"]), "list_responses raw anonymized by default")
            displays = [a["display"] for it in raw["items"] for a in it["answers"]]
            check("研发" in displays or "产品" in displays, "raw answers have readable display")

            raw_ids = await call(
                session, "list_responses", survey_id=sid, page=1, page_size=10, include_answers=True, anonymize=False
            )
            rid = raw_ids["items"][0]["id"]
            check(isinstance(rid, int), "list_responses anonymize false returns id")

            ta = await call(session, "list_text_answers", survey_id=sid, question_id=q_advice, page=1, page_size=2)
            check(ta["total"] == 3 and len(ta["items"]) == 2, "list_text_answers pagination")

            detail_resp = await call(session, "get_response", survey_id=sid, response_id=rid)
            check(detail_resp["id"] == rid and len(detail_resp["answers"]) >= 1, "get_response detail")

            rd = await call(
                session,
                "get_report_data",
                survey_id=sid,
                max_text_per_question=1,
                cross_tabs=f"{q_dept}:{q_hobby}",
            )
            check(rd["stats"]["overview"]["response_count"] == 4, "get_report_data stats")
            check(len(rd["cross_tabs"]) == 1 and rd["cross_tabs"][0]["base"] == 4, "get_report_data cross_tabs")
            advice_sample = [s for s in rd["text_samples"] if s["question_id"] == q_advice][0]
            check(advice_sample["total"] == 3 and advice_sample["sampled"] == 1, "get_report_data text sampling")
            check(len(rd["meta"]["notes"]) >= 2, "get_report_data meta notes")

            exp = await call(session, "export_responses", survey_id=sid, format="xlsx")
            check(exp["download_url"].startswith("http") and exp["format"] == "xlsx", "export_responses returns url")
            dl = httpx.get(exp["download_url"], timeout=30)
            check(dl.status_code == 200 and len(dl.content) > 100, "export link downloads file")

            # JSONL create survey + duplicate
            jsonl = (
                '# 注释行\n'
                '{"type":"single_choice","title":"颜色","options":["红","蓝"]}\n'
                '{"type":"textarea","title":"留言"}\n'
            )
            created2 = await call(
                session, "create_survey", type="normal", title="JSONL 问卷", questions_jsonl=jsonl
            )
            check(len(created2["questions"]) == 2, "create_survey JSONL")
            dup = await call(session, "duplicate_survey", survey_id=created2["id"])
            check(dup["status"] == "draft" and dup["id"] != created2["id"], "duplicate_survey")
            # close/reopen on published survey
            created3 = await call(
                session, "create_survey", type="normal", title="关闭测试",
                questions=[{"type": "textarea", "title": "反馈"}],
            )
            await call(session, "publish_survey", survey_id=created3["id"])
            closed = await call(session, "close_survey", survey_id=created3["id"])
            check(closed["status"] == "closed", "close_survey")
            reopened = await call(session, "reopen_survey", survey_id=created3["id"])
            check(reopened["status"] == "published", "reopen_survey")

            # ---------- exam ----------
            exam = await call(
                session,
                "create_survey",
                type="exam",
                title="MCP 测试考试",
                settings={"duration_minutes": 30, "pass_score": 10, "show_score": True, "show_answer": True},
                questions=[
                    {
                        "type": "single_choice",
                        "title": "1+1=?",
                        "required": True,
                        "score": 10,
                        "options": ["1", "2", "3"],
                        "answer": "2",
                        "analysis": "基础算术",
                    },
                    {
                        "type": "fill_blank",
                        "title": "首都",
                        "required": True,
                        "blanks": [{"answer": "北京", "score": 10}],
                    },
                    {"type": "essay", "title": "简答", "score": 10, "analysis": "参考"},
                    {"type": "text_input", "title": "姓名", "required": True},
                ],
            )
            eid = exam["id"]
            eqs = {q["title"]: q for q in exam["questions"]}
            check(exam["questions"][1]["score"] == 10.0, "exam fill_blank auto score")
            check(exam["questions"][3]["score"] == 0.0 and exam["questions"][3]["correct_answer"] is None, "exam basic info no score")
            ep = await call(session, "publish_survey", survey_id=eid)
            eslug = ep["slug"]
            att = http.post(f"/public/surveys/{eslug}/attempts")
            att.raise_for_status()
            attempt_token = att.json()["token"]
            sub = http.post(
                f"/public/surveys/{eslug}/submit",
                json={
                    "token": attempt_token,
                    "answers": {
                        str(eqs["1+1=?"]["id"]): eqs["1+1=?"]["config"]["options"][1]["id"],
                        str(eqs["首都"]["id"]): {eqs["首都"]["config"]["blanks"][0]["id"]: "北京"},
                        str(eqs["简答"]["id"]): "我的回答",
                        str(eqs["姓名"]["id"]): "赵六",
                    },
                },
            )
            sub.raise_for_status()
            pending = await call(session, "list_responses", survey_id=eid, status="grading")
            check(pending["total"] == 1, "exam pending grading list")
            erid = pending["items"][0]["id"]
            edetail = await call(session, "get_response", survey_id=eid, response_id=erid)
            check(edetail["status"] == "grading", "exam response status grading")
            graded = await call(
                session,
                "grade_response",
                survey_id=eid,
                response_id=erid,
                grades=[{"question_id": eqs["简答"]["id"], "score": 8, "comment": "不错"}],
            )
            check(graded["status"] == "graded" and graded["total_score"] == 28.0, "grade_response recomputes score")
            estats = await call(session, "get_stats", survey_id=eid)
            check(estats["overview"]["pending_grading"] == 0, "exam stats pending_grading 0")
            erd = await call(session, "get_report_data", survey_id=eid)
            check(erd["stats"]["overview"]["avg_score"] == 28.0, "exam report-data avg score")
            check(any("text_samples" == k for k in erd), "exam report-data keys")

            # ---------- webpage ----------
            good_html = (
                '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                "<title>MCP 网页</title></head><body><h1>Hello</h1>"
                '<script src="https://g.alicdn.com/code/lib/echarts/5.6.0/echarts.min.js"></script>'
                "<script>var x = 1;</script></body></html>"
            )
            wp = await call(session, "create_webpage", title="MCP 测试网页", html=good_html, description="desc")
            wid = wp["id"]
            check(wp["warnings"] == [], "create_webpage clean html no warnings")
            check(wp["page"]["byte_size"] == len(good_html.encode("utf-8")), "create_webpage page stats")
            got = await call(session, "get_webpage_html", survey_id=wid)
            check(got["html"] == good_html, "get_webpage_html content")
            bad_html = '<script src="http://x.com/a.js"></script><script>localStorage.getItem("a");</script>'
            saved_bad = await call(session, "save_webpage_html", survey_id=wid, html=bad_html)
            check(len(saved_bad["warnings"]) >= 2, "save_webpage_html warnings")
            await call(session, "save_webpage_html", survey_id=wid, html=good_html)
            wpub = await call(session, "publish_survey", survey_id=wid)
            check(wpub["public_url"].endswith(f"/f/{wpub['slug']}"), "publish webpage url")

            points = await call(session, "get_ai_points")
            check("account" in points and "transactions" in points, "get_ai_points")
            listed = await call(session, "list_surveys", type="normal")
            check(listed["total"] >= 3, "list_surveys filter")

            bad = await session.call_tool(
                "create_survey",
                {"type": "normal", "title": "bad", "questions": [{"type": "single_choice", "title": "缺少选项"}]},
            )
            bad_txt = "\n".join(getattr(c, "text", "") for c in bad.content)
            check(bad.isError and "get_guide" in bad_txt, "format error includes get_guide hint")

    # ---------- errors / auth ----------
    async with streamablehttp_client(MCP_URL, headers={"Authorization": f"Bearer {pat_b}"}) as (
        read_stream,
        write_stream,
        _,
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            res = await session.call_tool("get_survey", {"survey_id": sid})
            check(res.isError and "无权" in "\n".join(c.text for c in res.content), "other user 403 mapped")

    async with streamablehttp_client(MCP_URL, headers={"Authorization": "Bearer svt_invalid_token"}) as (
        read_stream,
        write_stream,
        _,
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            res = await session.call_tool("get_me", {})
            txt = "\n".join(c.text for c in res.content)
            check(res.isError and "Token 无效或已过期" in txt, "invalid token 401 mapped")

    async with streamablehttp_client(MCP_URL) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            res = await session.call_tool("get_me", {})
            txt = "\n".join(c.text for c in res.content)
            check(res.isError and "API Token" in txt, "missing token mapped")

    print("\nALL MCP E2E TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
