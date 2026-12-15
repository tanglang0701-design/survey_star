"""surveyStar MCP 相关后端接口端到端测试。

覆盖：API Token 管理/鉴权、导出短时链接、交叉分析、原始答卷分页、文本答案分页、报告数据集。
用法（需先启动后端 127.0.0.1:8000）：uv run python scripts/e2e_mcp_test.py
"""
import sys
import uuid

import httpx

BASE = "http://127.0.0.1:8000/api/v1"
C = httpx.Client(base_url=BASE, timeout=30)
created_user_ids: list[int] = []


def uid(p="x"):
    return f"{p}_{uuid.uuid4().hex[:8]}"


def check(cond, msg):
    if not cond:
        print(f"[FAIL] {msg}")
        sys.exit(1)
    print(f"[OK] {msg}")


def expect(r, code, msg):
    if r.status_code != code:
        print(f"[FAIL] {msg}: expected {code}, got {r.status_code}: {r.text[:500]}")
        sys.exit(1)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def register(prefix="tester"):
    uname = uid(prefix)
    r = C.post("/auth/register", json={"username": uname, "password": "pass123456", "nickname": "MCP测试"})
    expect(r, 200, "register")
    data = r.json()
    created_user_ids.append(data["user"]["id"])
    return data["access_token"], data["user"]["id"]


def main():
    token, user_id = register()
    H = auth(token)

    # ---------- API Token ----------
    r = C.get("/auth/tokens", headers=H)
    expect(r, 200, "list tokens initially")
    check(r.json()["items"] == [], "token list empty initially")

    r = C.post("/auth/tokens", json={"name": "Claude Code", "expires_in_days": 30}, headers=H)
    expect(r, 200, "create token")
    tok = r.json()
    check(tok["token"].startswith("svt_"), "token has svt_ prefix")
    check(tok["token_prefix"] == tok["token"][:10], "token prefix correct")
    pat = tok["token"]
    token_id = tok["id"]

    r = C.get("/auth/tokens", headers=H)
    expect(r, 200, "list tokens")
    items = r.json()["items"]
    check(len(items) == 1 and items[0]["is_active"] is True, "token listed active")
    check("token" not in items[0] and "token_hash" not in items[0], "list does not expose token/hash")

    # invalid inputs
    expect(C.post("/auth/tokens", json={"name": " ", "expires_in_days": 30}, headers=H), 400, "empty name rejected")
    expect(C.post("/auth/tokens", json={"name": "x", "expires_in_days": 0}, headers=H), 400, "days=0 rejected")
    expect(C.post("/auth/tokens", json={"name": "x", "expires_in_days": 366}, headers=H), 400, "days=366 rejected")

    # PAT auth works
    P = auth(pat)
    r = C.get("/auth/me", headers=P)
    expect(r, 200, "PAT auth me")
    check(r.json()["id"] == user_id, "PAT resolves same user")
    r = C.get("/surveys", headers=P)
    expect(r, 200, "PAT access surveys")

    # last_used_at updated
    r = C.get("/auth/tokens", headers=H)
    check(r.json()["items"][0]["last_used_at"] is not None, "last_used_at updated after use")

    # PAT cannot manage tokens
    expect(C.get("/auth/tokens", headers=P), 403, "PAT cannot list tokens")
    expect(C.post("/auth/tokens", json={"name": "evil"}, headers=P), 403, "PAT cannot create token")
    expect(C.delete(f"/auth/tokens/{token_id}", headers=P), 403, "PAT cannot revoke token")

    # invalid PAT
    expect(C.get("/auth/me", headers=auth("svt_" + "x" * 40)), 401, "invalid PAT rejected")
    expect(C.get("/surveys"), 401, "no auth rejected")

    # active token limit = 10
    created_ids = [token_id]
    for i in range(9):
        r = C.post("/auth/tokens", json={"name": f"t{i}", "expires_in_days": 7}, headers=H)
        expect(r, 200, f"create token #{i + 2}")
        created_ids.append(r.json()["id"])
    r = C.post("/auth/tokens", json={"name": "overflow", "expires_in_days": 7}, headers=H)
    expect(r, 409, "11th active token rejected with 409")
    r = C.delete(f"/auth/tokens/{created_ids[-1]}", headers=H)
    expect(r, 200, "revoke one token")
    r = C.post("/auth/tokens", json={"name": "after-revoke", "expires_in_days": 7}, headers=H)
    expect(r, 200, "can create after revoking")
    created_ids.append(r.json()["id"])

    # revoked PAT invalid
    expect(C.delete(f"/auth/tokens/{token_id}", headers=H), 200, "revoke PAT token")
    expect(C.get("/surveys", headers=P), 401, "revoked PAT rejected")
    expect(C.delete(f"/auth/tokens/{token_id}", headers=H), 200, "revoke idempotent")

    # create a fresh PAT for the rest of the tests
    r = C.post("/auth/tokens", json={"name": "MCP", "expires_in_days": 90}, headers=H)
    expect(r, 200, "create fresh PAT")
    P = auth(r.json()["token"])

    # other user for ownership checks
    token_b, _ = register()
    HB = auth(token_b)

    # ---------- normal survey with responses ----------
    r = C.post("/surveys", json={"type": "normal", "title": "MCP 接口测试"}, headers=H)
    expect(r, 200, "create normal survey")
    sid, slug = r.json()["id"], r.json()["slug"]
    o1, o2 = uid("o"), uid("o")
    m1, m2, m3 = uid("m"), uid("m"), uid("m")
    questions = [
        {"type": "single_choice", "title": "性别", "required": True,
         "config": {"options": [{"id": o1, "label": "男"}, {"id": o2, "label": "女"}]}},
        {"type": "multi_choice", "title": "兴趣", "required": False,
         "config": {"options": [{"id": m1, "label": "读书"}, {"id": m2, "label": "运动"}, {"id": m3, "label": "音乐"}]}},
        {"type": "textarea", "title": "建议", "required": False, "config": {"max_length": 500}},
        {"type": "fill_blank", "title": "姓名", "required": False, "config": {"max_length": 20}},
    ]
    r = C.put(f"/surveys/{sid}/design", json={"questions": questions}, headers=H)
    expect(r, 200, "save normal design")
    qids = [q["id"] for q in r.json()["questions"]]
    q_gender, q_hobby, q_advice, q_name = qids
    expect(C.post(f"/surveys/{sid}/publish", headers=H), 200, "publish normal survey")

    submissions = [
        {str(q_gender): o1, str(q_hobby): [m1, m2], str(q_advice): "建议很好", str(q_name): "张三"},
        {str(q_gender): o1, str(q_hobby): [m1], str(q_advice): "希望改进", str(q_name): "李四"},
        {str(q_gender): o2, str(q_hobby): [m2, m3], str(q_advice): "一般", str(q_name): "王五"},
        {str(q_gender): o2, str(q_hobby): [m1, m2]},
    ]
    for i, ans in enumerate(submissions):
        r = C.post(f"/public/surveys/{slug}/submit", json={"answers": ans})
        expect(r, 200, f"submit response {i + 1}")

    # ---------- cross-tab ----------
    r = C.get(f"/surveys/{sid}/cross-tab", params={"row_question_id": q_gender, "col_question_id": q_hobby}, headers=P)
    expect(r, 200, "cross-tab via PAT")
    ct = r.json()
    check(ct["base"] == 4 and ct["total_responses"] == 4, "cross-tab base/total correct")
    rows = {row["option_id"]: row for row in ct["rows"]}
    cells = {c["option_id"]: c for c in rows[o1]["cells"]}
    check(rows[o1]["row_total"] == 2 and rows[o2]["row_total"] == 2, "cross-tab row totals correct")
    check(cells[m1]["count"] == 2 and cells[m2]["count"] == 1 and cells[m3]["count"] == 0, "cross-tab x-gender counts correct")
    check(cells[m1]["row_percent"] == 100.0 and cells[m2]["row_percent"] == 50.0, "cross-tab row_percent correct")
    check(cells[m1]["col_percent"] == 66.7, "cross-tab col_percent correct")
    check(any("多选" in n for n in ct["notes"]), "cross-tab multi-choice note present")

    expect(C.get(f"/surveys/{sid}/cross-tab", params={"row_question_id": q_advice, "col_question_id": q_hobby}, headers=H), 400, "cross-tab non-choice rejected")
    expect(C.get(f"/surveys/{sid}/cross-tab", params={"row_question_id": q_gender, "col_question_id": q_gender}, headers=H), 400, "cross-tab same question rejected")
    expect(C.get(f"/surveys/{sid}/cross-tab", params={"row_question_id": q_gender, "col_question_id": 999999}, headers=H), 404, "cross-tab missing question 404")
    expect(C.get(f"/surveys/{sid}/cross-tab", params={"row_question_id": q_gender, "col_question_id": q_hobby}, headers=HB), 403, "cross-tab other user 403")
    expect(C.get(f"/surveys/{sid}/cross-tab", params={"row_question_id": q_gender, "col_question_id": q_hobby}), 401, "cross-tab no auth 401")

    # ---------- raw responses ----------
    r = C.get(f"/surveys/{sid}/responses/raw", params={"page": 1, "page_size": 2}, headers=P)
    expect(r, 200, "raw responses page 1")
    raw = r.json()
    check(raw["total"] == 4 and len(raw["items"]) == 2 and raw["page"] == 1 and raw["page_size"] == 2, "raw responses pagination correct")
    check(all("id" not in item for item in raw["items"]), "raw responses anonymize hides id by default")
    check(len(raw["questions"]) == 4, "raw responses includes question metadata")
    all_display = [a["display"] for item in raw["items"] for a in item["answers"]]
    check("男" in all_display or "女" in all_display, "raw responses answer display uses labels")
    check(all("value" in a for item in raw["items"] for a in item["answers"]), "raw responses includes raw value")

    r = C.get(f"/surveys/{sid}/responses/raw", params={"page": 1, "page_size": 10, "anonymize": "false"}, headers=P)
    expect(r, 200, "raw responses with ids")
    check(all(isinstance(item.get("id"), int) for item in r.json()["items"]), "anonymize=false returns response ids")

    r2 = C.get(f"/surveys/{sid}/responses/raw", params={"page": 2, "page_size": 2}, headers=P)
    check(len(r2.json()["items"]) == 2, "raw responses page 2 correct")
    nos = {item["no"] for item in raw["items"]} | {item["no"] for item in r2.json()["items"]}
    check(nos == {1, 2, 3, 4}, "raw responses sequence numbers cover 1..4")
    expect(C.get(f"/surveys/{sid}/responses/raw", params={"status": "bad"}, headers=H), 400, "raw responses invalid status rejected")
    expect(C.get(f"/surveys/{sid}/responses/raw", headers=HB), 403, "raw responses other user 403")

    # ---------- text answers ----------
    r = C.get(f"/surveys/{sid}/questions/{q_advice}/answers", params={"page": 1, "page_size": 2}, headers=P)
    expect(r, 200, "text answers page 1")
    ta = r.json()
    check(ta["total"] == 3 and len(ta["items"]) == 2, "text answers pagination correct")
    check(ta["question"]["id"] == q_advice, "text answers question meta correct")
    r2 = C.get(f"/surveys/{sid}/questions/{q_advice}/answers", params={"page": 2, "page_size": 2}, headers=P)
    check(len(r2.json()["items"]) == 1, "text answers page 2 correct")
    texts = {i["text"] for i in ta["items"] + r2.json()["items"]}
    check(texts == {"建议很好", "希望改进", "一般"}, "text answers content correct")
    expect(C.get(f"/surveys/{sid}/questions/{q_gender}/answers", headers=P), 400, "text answers non-text question rejected")
    expect(C.get(f"/surveys/{sid}/questions/999999/answers", headers=P), 404, "text answers missing question 404")
    expect(C.get(f"/surveys/{sid}/questions/{q_advice}/answers", headers=HB), 403, "text answers other user 403")

    # ---------- report data ----------
    r = C.get(
        f"/surveys/{sid}/report-data",
        params={"max_text_per_question": 1, "cross_tabs": f"{q_gender}:{q_hobby}"},
        headers=P,
    )
    expect(r, 200, "report-data normal")
    rd = r.json()
    check(rd["survey"]["id"] == sid and rd["survey"]["response_count"] == 4, "report-data survey summary correct")
    check(rd["stats"]["overview"]["response_count"] == 4, "report-data includes stats")
    check(len(rd["cross_tabs"]) == 1 and rd["cross_tabs"][0]["base"] == 4, "report-data includes cross tab")
    sample_map = {s["question_id"]: s for s in rd["text_samples"]}
    check(sample_map[q_advice]["total"] == 3 and sample_map[q_advice]["sampled"] == 1 and sample_map[q_advice]["sampling"] == "evenly_sampled", "report-data text evenly sampled")
    check(len(sample_map[q_advice]["items"]) == 1, "report-data sampled item count correct")
    check(len(rd["meta"]["notes"]) >= 2 and rd["meta"]["valid_response_count"] == 4, "report-data meta notes present")

    r = C.get(f"/surveys/{sid}/report-data", params={"max_text_per_question": 50}, headers=H)
    expect(r, 200, "report-data without cross tabs")
    rd_full = r.json()
    check(rd_full["cross_tabs"] == [], "report-data empty cross tabs")
    check(sample_map[q_advice]["total"] == 3, "report-data text total stable")
    adv = {s["question_id"]: s for s in rd_full["text_samples"]}[q_advice]
    check(adv["sampled"] == 3 and adv["sampling"] == "full", "report-data full sampling when under limit")

    expect(C.get(f"/surveys/{sid}/report-data", params={"cross_tabs": "1-2"}, headers=H), 400, "report-data bad cross_tabs format rejected")
    expect(C.get(f"/surveys/{sid}/report-data", params={"cross_tabs": f"{q_gender}:{q_advice}"}, headers=H), 400, "report-data non-choice cross tab rejected")
    expect(C.get(f"/surveys/{sid}/report-data", params={"max_text_per_question": 0}, headers=H), 422, "report-data max_text_per_question bounds")
    expect(C.get(f"/surveys/{sid}/report-data", headers=HB), 403, "report-data other user 403")

    # ---------- export links ----------
    r = C.post(f"/surveys/{sid}/export-links", json={"format": "xlsx"}, headers=P)
    expect(r, 200, "create export link xlsx")
    link = r.json()
    check(link["download_url"].endswith(link["download_url"].split("/")[-1]) and "/api/v1/public/exports/" in link["download_url"], "export download_url shape correct")
    check(link["filename"].endswith(".xlsx"), "export filename correct")
    dl = C.get(link["download_url"])
    expect(dl, 200, "download export via link")
    check("spreadsheetml" in dl.headers.get("content-type", ""), "xlsx content-type correct")
    check("attachment" in dl.headers.get("content-disposition", ""), "export csv content-disposition correct")

    r = C.post(f"/surveys/{sid}/export-links", json={"format": "csv"}, headers=P)
    expect(r, 200, "create export link csv")
    dl = C.get(r.json()["download_url"])
    expect(dl, 200, "download csv via link")
    check("text/csv" in dl.headers.get("content-type", ""), "csv content-type correct")

    expect(C.post(f"/surveys/{sid}/export-links", json={"format": "pdf"}, headers=P), 400, "export invalid format rejected")
    expect(C.post(f"/surveys/{sid}/export-links", json={"format": "xlsx"}, headers=HB), 403, "export other user 403")
    expect(C.get("/public/exports/not-a-token"), 400, "invalid export token rejected")

    # ---------- exam report / pending grading ----------
    r = C.post("/surveys", json={"type": "exam", "title": "MCP 考试测试"}, headers=H)
    expect(r, 200, "create exam")
    eid, eslug = r.json()["id"], r.json()["slug"]
    eo1, eo2 = uid("eo"), uid("eo")
    r = C.put(
        f"/surveys/{eid}/design",
        json={"questions": [
            {"type": "single_choice", "title": "选择题", "required": True, "score": 5,
             "config": {"options": [{"id": eo1, "label": "正确"}, {"id": eo2, "label": "错误"}]},
             "correct_answer": {"answer": eo1}},
            {"type": "essay", "title": "简答题", "required": True, "score": 5, "config": {"max_length": 1000}},
            {"type": "text_input", "title": "姓名", "required": False},
        ]},
        headers=H,
    )
    expect(r, 200, "save exam design")
    eq = r.json()["questions"]
    eq_choice, eq_essay, eq_name = [q["id"] for q in eq]
    r = C.put(f"/surveys/{eid}", json={"settings": {"pass_score": 6, "duration_minutes": 0}}, headers=H)
    expect(r, 200, "update exam settings")
    expect(C.post(f"/surveys/{eid}/publish", headers=H), 200, "publish exam")
    r = C.post(f"/public/surveys/{eslug}/attempts")
    expect(r, 200, "start exam attempt")
    attempt_token = r.json()["token"]
    r = C.post(
        f"/public/surveys/{eslug}/submit",
        json={"token": attempt_token, "answers": {str(eq_choice): eo1, str(eq_essay): "这是我的回答", str(eq_name): "赵六"}},
    )
    expect(r, 200, "submit exam")
    check(r.json()["status"] == "grading", "exam with essay is pending grading")

    r = C.get(f"/surveys/{eid}/report-data", params={"cross_tabs": f"{eq_choice}:{eq_essay}"}, headers=H)
    expect(r, 400, "exam report cross-tab on essay rejected")
    r = C.get(f"/surveys/{eid}/report-data", headers=H)
    expect(r, 200, "exam report-data")
    erd = r.json()
    check(erd["stats"]["overview"]["pending_grading"] == 1, "exam report pending_grading=1")
    check(any("待阅卷" in n for n in erd["meta"]["notes"]), "exam report pending grading note")
    check(any("及格线" not in n for n in erd["meta"]["notes"]), "exam report notes present")
    essay_samples = [s for s in erd["text_samples"] if s["question_id"] == eq_essay]
    check(len(essay_samples) == 1 and essay_samples[0]["total"] == 1, "exam report text samples include essay")

    r = C.get(f"/surveys/{eid}/responses", params={"status": "grading"}, headers=H)
    rid = r.json()["items"][0]["id"]
    r = C.post(f"/surveys/{eid}/responses/{rid}/grade", json={"grades": [{"question_id": eq_essay, "score": 4, "comment": "不错"}]}, headers=H)
    expect(r, 200, "grade essay")
    r = C.get(f"/surveys/{eid}/report-data", headers=H)
    check(r.json()["stats"]["overview"]["pending_grading"] == 0, "exam report pending_grading=0 after grade")

    # exam raw responses includes display/score
    r = C.get(f"/surveys/{eid}/responses/raw", headers=H)
    expect(r, 200, "exam raw responses")
    item = r.json()["items"][0]
    check(item["total_score"] == 9.0 and item["passed"] is True, "exam raw response shows auto-recomputed score")
    check(any(a["display"] == "这是我的回答" for a in item["answers"]), "exam raw answers display readable")
    r = C.get(f"/surveys/{eid}/questions/{eq_essay}/answers", headers=H)
    expect(r, 200, "exam essay text answers")
    check(r.json()["items"][0]["score"] == 4.0 and r.json()["items"][0]["comment"] == "不错", "essay text answer includes score/comment")

    print("\nALL MCP BACKEND TESTS PASSED")
    print("USER_IDS:", ",".join(map(str, created_user_ids)))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("[ERROR]", repr(exc))
        raise
