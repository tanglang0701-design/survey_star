"""surveyStar 后端端到端冒烟测试（开发验证用）。

用法：uv run python scripts/e2e_test.py
会创建测试账号与问卷，结束时直接清理测试数据。
"""
import json
import sys
import time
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


def main():
    uname = uid("tester")
    r = C.post("/auth/register", json={"username": uname, "password": "pass123456", "nickname": "测试员"})
    expect(r, 200, "注册")
    data = r.json()
    token = data["access_token"]
    created_user_ids.append(data["user"]["id"])
    H = auth(token)

    expect(C.post("/auth/register", json={"username": uname, "password": "pass123456"}), 400, "重复用户名被拒绝")
    expect(C.get("/surveys"), 401, "未登录访问被拒绝")
    expect(C.post("/auth/login", json={"username": uname, "password": "wrong"}), 400, "错误密码被拒绝")
    expect(C.post("/auth/login", json={"username": uname, "password": "pass123456"}), 200, "登录成功")
    expect(C.get("/auth/me", headers=H), 200, "获取当前用户")

    # ---------- 普通问卷 ----------
    r = C.post("/surveys", json={"type": "normal"}, headers=H)
    expect(r, 200, "创建普通问卷")
    s = r.json()
    sid, slug = s["id"], s["slug"]
    o1, o2, o3, o4, tc1 = uid("o"), uid("o"), uid("o"), uid("o"), "true"
    do1, do2 = uid("dd"), uid("dd")
    r1, r2, c1, c2 = uid("r"), uid("r"), uid("c"), uid("c")
    to1, to2 = uid("o"), uid("o")
    questions = [
        {"type": "single_choice", "title": "您的性别", "required": True,
         "config": {"options": [{"id": o1, "label": "男"}, {"id": o2, "label": "女"}, {"id": o3, "label": "保密"}]}},
        {"type": "multi_choice", "title": "兴趣爱好", "required": False,
         "config": {"options": [{"id": o1, "label": "读书"}, {"id": o2, "label": "运动"}, {"id": o3, "label": "音乐"}]}},
        {"type": "dropdown", "title": "学历", "required": False,
         "config": {"options": [{"id": do1, "label": "本科"}, {"id": do2, "label": "硕士"}]}},
        {"type": "fill_blank", "title": "姓名", "required": False, "config": {"max_length": 20, "placeholder": "请输入"}},
        {"type": "textarea", "title": "建议", "required": False, "config": {"max_length": 500}},
        {"type": "ranking", "title": "排序题", "required": False,
         "config": {"options": [{"id": o1, "label": "A"}, {"id": o2, "label": "B"}, {"id": o3, "label": "C"}]}},
        {"type": "nps", "title": "推荐意愿", "required": False, "config": {"min_label": "不推荐", "max_label": "推荐"}},
        {"type": "datetime", "title": "日期", "required": False, "config": {"mode": "date", "min": "2020-01-01", "max": "2030-12-31"}},
        {"type": "matrix_fill", "title": "矩阵填空", "required": False,
         "config": {"rows": [{"id": r1, "label": "行1"}, {"id": r2, "label": "行2"}],
                    "columns": [{"id": c1, "label": "列1"}, {"id": c2, "label": "列2"}]}},
        {"type": "matrix_single", "title": "矩阵单选", "required": False,
         "config": {"rows": [{"id": r1, "label": "行1"}], "options": [{"id": to1, "label": "满意"}, {"id": to2, "label": "不满意"}]}},
        {"type": "matrix_multi", "title": "矩阵多选", "required": False,
         "config": {"rows": [{"id": r1, "label": "行1"}], "options": [{"id": to1, "label": "优点1"}, {"id": to2, "label": "优点2"}]}},
        {"type": "table_fill", "title": "表格填空", "required": False,
         "config": {"rows": [{"id": r1, "label": "第一行"}], "columns": [{"id": c1, "label": "姓名"}, {"id": c2, "label": "年龄"}]}},
        {"type": "table_dropdown", "title": "表格下拉", "required": False,
         "config": {"rows": [{"id": r1, "label": "第一行"}],
                    "columns": [{"id": c1, "label": "评价", "options": [{"id": to1, "label": "好"}, {"id": to2, "label": "差"}]},
                                {"id": c2, "label": "状态", "options": [{"id": to1, "label": "是"}, {"id": to2, "label": "否"}]}]}},
        {"type": "paragraph", "title": "<p>请认真填写以下内容</p>"},
        {"type": "page_break", "title": ""},
    ]
    r = C.put(f"/surveys/{sid}/design", json={"questions": questions}, headers=H)
    expect(r, 200, "保存普通问卷设计")
    s = r.json()
    qids = [q["id"] for q in s["questions"]]
    check(len(qids) == len(questions) and all(isinstance(i, int) for i in qids), "题目获得稳定整数 ID")
    # 校验选项 ID 被保留
    check(s["questions"][0]["config"]["options"][0]["id"] == o1, "选项 ID 保留")
    # 未发布访问公开链接
    expect(C.get(f"/public/surveys/{slug}"), 404, "未发布问卷不可公开访问")
    r = C.post(f"/surveys/{sid}/publish", headers=H)
    expect(r, 200, "发布普通问卷")
    r = C.get(f"/public/surveys/{slug}")
    expect(r, 200, "公开获取普通问卷")
    pub = r.json()
    check(len(pub["questions"]) == len(questions), "公开问卷题目数量一致")

    # 必答校验
    r = C.post(f"/public/surveys/{slug}/submit", json={"answers": {}})
    expect(r, 400, "缺少必答题被拒绝")
    # 无效选项
    r = C.post(f"/public/surveys/{slug}/submit", json={"answers": {str(qids[0]): "not-exist"}})
    expect(r, 400, "无效选项被拒绝")
    # 完整作答
    full_answers = {
        str(qids[0]): o2,
        str(qids[1]): [o1, o3],
        str(qids[2]): do1,
        str(qids[3]): "张三",
        str(qids[4]): "多行建议内容",
        str(qids[5]): [o3, o1, o2],
        str(qids[6]): 9,
        str(qids[7]): "2026-05-01",
        str(qids[8]): {r1: {c1: "值1", c2: "值2"}, r2: {c1: "值3"}},
        str(qids[9]): {r1: to1},
        str(qids[10]): {r1: [to1, to2]},
        str(qids[11]): {r1: {c1: "李四", c2: "30"}},
        str(qids[12]): {r1: {c1: to1, c2: to2}},
    }
    r = C.post(f"/public/surveys/{slug}/submit", json={"answers": full_answers})
    expect(r, 200, "提交普通问卷")
    sub = r.json()
    check(sub["submitted"] is True and "感谢" in sub["submit_text"], "普通问卷提交返回成功文案")
    r = C.get(f"/public/responses/{sub['token']}/result")
    expect(r, 200, "查看普通问卷结果")
    check(r.json()["type"] == "normal", "普通问卷结果类型正确")

    # 再提交一份部分作答
    r = C.post(f"/public/surveys/{slug}/submit", json={"answers": {str(qids[0]): o1, str(qids[6]): 3, str(qids[5]): [o1, o2, o3]}})
    expect(r, 200, "提交第二份普通答卷")

    # 统计
    r = C.get(f"/surveys/{sid}/stats", headers=H)
    expect(r, 200, "获取普通问卷统计")
    st = r.json()
    check(st["overview"]["response_count"] == 2, "统计答卷数为 2")
    q0 = next(q for q in st["questions"] if q["id"] == qids[0])
    check({o["id"]: o["count"] for o in q0["options"]}[o2] == 1, "单选统计正确")
    qnps = next(q for q in st["questions"] if q["id"] == qids[6])
    check(qnps["promoters"] == 1 and qnps["detractors"] == 1, "NPS 统计正确")
    qrank = next(q for q in st["questions"] if q["id"] == qids[5])
    check(qrank["options"][0]["avg_rank"] == 1.5, "排序题平均排名正确")

    # 答卷列表与详情
    r = C.get(f"/surveys/{sid}/responses", headers=H)
    expect(r, 200, "答卷列表")
    rl = r.json()
    check(rl["total"] == 2, "答卷列表总数 2")
    rid = rl["items"][0]["id"]
    r = C.get(f"/surveys/{sid}/responses/{rid}", headers=H)
    expect(r, 200, "答卷详情")

    # 导出
    r = C.get(f"/surveys/{sid}/export?format=xlsx", headers=H)
    expect(r, 200, "导出 xlsx")
    check(len(r.content) > 1000, "xlsx 内容非空")
    r = C.get(f"/surveys/{sid}/export?format=csv", headers=H)
    expect(r, 200, "导出 csv")
    check("答卷编号" in r.content.decode("utf-8-sig"), "csv 表头正确")

    # ---------- 已答卷编辑规则 ----------
    s = C.get(f"/surveys/{sid}", headers=H).json()
    check(s["has_responses"] is True and o2 in s["used_ids"], "返回已答卷状态与已使用选项 ID")
    qs = s["questions"]

    # 删除题目
    bad = [q for q in qs if q["id"] != qids[0]]
    for i, q in enumerate(bad):
        q["position"] = i
    r = C.put(f"/surveys/{sid}/design", json={"questions": bad}, headers=H)
    expect(r, 400, "已有答卷时删除题目被拒绝")
    # 修改题型
    bad2 = json.loads(json.dumps(qs))
    bad2[0]["type"] = "multi_choice"
    r = C.put(f"/surveys/{sid}/design", json={"questions": bad2}, headers=H)
    expect(r, 400, "已有答卷时修改题型被拒绝")
    # 删除已作答选项 o2（被第一份答卷选择）
    bad3 = json.loads(json.dumps(qs))
    bad3[0]["config"]["options"] = [o for o in bad3[0]["config"]["options"] if o["id"] != o2]
    r = C.put(f"/surveys/{sid}/design", json={"questions": bad3}, headers=H)
    expect(r, 400, "已有答卷时删除已作答选项被拒绝")
    # 删除未作答选项 o3（单选被选的是 o2 和 o1；o3 也用于多选题被选择了，所以换一个真正未使用的：用下拉题 o2 未选）
    good = json.loads(json.dumps(qs))
    dd = next(q for q in good if q["id"] == qids[2])
    dd["config"]["options"] = [o for o in dd["config"]["options"] if o["id"] != do2]
    r = C.put(f"/surveys/{sid}/design", json={"questions": good}, headers=H)
    expect(r, 200, "已有答卷时允许删除未被作答的选项")
    qs = r.json()["questions"]
    # 隐藏第一题 + 新增一题
    qs[0]["is_hidden"] = True
    qs.append({"type": "fill_blank", "title": "新增题目", "required": False, "config": {}})
    r = C.put(f"/surveys/{sid}/design", json={"questions": qs}, headers=H)
    expect(r, 200, "隐藏题目并新增题目")
    s2 = r.json()
    new_qid = s2["questions"][-1]["id"]
    pub2 = C.get(f"/public/surveys/{slug}").json()
    check(all(q["id"] != qids[0] for q in pub2["questions"]), "隐藏题目不出现在公开问卷中")
    check(any(q["id"] == new_qid for q in pub2["questions"]), "新增题目出现在公开问卷中")
    r = C.post(f"/public/surveys/{slug}/submit", json={"answers": {str(qids[0]): o1}})
    expect(r, 400, "提交隐藏题目的答案被拒绝")
    r = C.post(f"/public/surveys/{slug}/submit", json={"answers": {str(new_qid): "新题目答案"}})
    expect(r, 200, "隐藏必答题后无需再答该题，新增题目可作答")
    st = C.get(f"/surveys/{sid}/stats", headers=H).json()
    q0s = next(q for q in st["questions"] if q["id"] == qids[0])
    check(q0s["is_hidden"] is True and st["overview"]["response_count"] == 3, "隐藏题目历史统计保留")

    # 复制问卷
    r = C.post(f"/surveys/{sid}/duplicate", headers=H)
    expect(r, 200, "复制问卷")
    dup = r.json()
    check(dup["status"] == "draft" and dup["id"] != sid and all(q["id"] not in qids for q in dup["questions"]), "副本为新草稿并生成新题目 ID")
    check(dup["questions"][0]["config"]["options"][0]["id"] != o1, "副本生成新选项 ID")

    # 权限隔离
    uname2 = uid("other")
    r = C.post("/auth/register", json={"username": uname2, "password": "pass123456"})
    token2 = r.json()["access_token"]
    created_user_ids.append(r.json()["user"]["id"])
    expect(C.get(f"/surveys/{sid}", headers=auth(token2)), 403, "其他用户无权访问问卷")
    expect(C.get(f"/surveys/{sid}/stats", headers=auth(token2)), 403, "其他用户无权访问统计")
    expect(C.delete(f"/surveys/{sid}", headers=auth(token2)), 403, "其他用户无权删除问卷")

    # 删除功能：已有答卷的问卷始终可以删除（连同全部答卷与题目一并清理）
    r = C.delete(f"/surveys/{sid}", headers=H)
    expect(r, 200, "已有答卷的问卷可以删除")
    expect(C.get(f"/surveys/{sid}", headers=H), 404, "删除后问卷不存在")
    expect(C.get(f"/surveys/{sid}/stats", headers=H), 404, "删除后统计不可访问")
    expect(C.get(f"/public/surveys/{slug}"), 404, "删除后公开分享链接不可访问")

    # ---------- 考试 ----------
    r = C.post("/surveys", json={"type": "exam", "title": "期末考试"}, headers=H)
    expect(r, 200, "创建考试")
    es = r.json()
    eid, eslug = es["id"], es["slug"]
    eo1, eo2, eo3, eo4 = uid("o"), uid("o"), uid("o"), uid("o")
    b1, b2 = uid("b"), uid("b")
    dept1, dept2 = uid("o"), uid("o")
    check(es["settings"].get("pass_score") == 0, "新考试默认不设置及格线（pass_score=0）")
    eqs = [
        {"type": "single_choice", "title": "1+1=?", "required": True, "score": 10,
         "config": {"options": [{"id": eo1, "label": "1"}, {"id": eo2, "label": "2"}, {"id": eo3, "label": "3"}]},
         "correct_answer": {"answer": eo2}, "analysis": "基础运算"},
        {"type": "multi_choice", "title": "多选题", "required": True, "score": 10,
         "config": {"options": [{"id": eo1, "label": "A"}, {"id": eo2, "label": "B"}, {"id": eo3, "label": "C"}, {"id": eo4, "label": "D"}]},
         "correct_answer": {"answer": [eo1, eo2]}, "analysis": "AB 正确"},
        {"type": "true_false", "title": "判断题", "required": True, "score": 5,
         "config": {}, "correct_answer": {"answer": "true"}, "analysis": "正确"},
        {"type": "fill_blank", "title": "填空题", "required": True, "score": 10,
         "config": {"blanks": [
             {"id": b1, "placeholder": "第一空", "answer": "北京", "match": "exact", "ignore_case": False, "score": 5},
             {"id": b2, "placeholder": "第二空", "answer": "China", "match": "contains", "ignore_case": True, "score": 5},
         ]},
         "correct_answer": None, "analysis": "首都"},
        {"type": "essay", "title": "简答题", "required": False, "score": 15,
         "config": {"max_length": 1000, "placeholder": "请简述"}, "correct_answer": None, "analysis": "言之有理即可"},
        # 基础信息题型（不计分、无正确答案）
        {"type": "text_input", "title": "姓名", "required": True, "score": 0,
         "config": {"max_length": 50, "placeholder": "请输入姓名"}, "correct_answer": None},
        {"type": "dropdown", "title": "所属部门", "required": False, "score": 0,
         "config": {"options": [{"id": dept1, "label": "研发部"}, {"id": dept2, "label": "市场部"}]}, "correct_answer": None},
    ]
    r = C.put(f"/surveys/{eid}/design", json={"questions": eqs}, headers=H)
    expect(r, 200, "保存考试设计（含基础信息题型）")
    saved_exam = r.json()
    etq = [q["id"] for q in saved_exam["questions"]]
    check(saved_exam["total_score"] == 50.0, "基础信息题不计入试卷总分")
    bi = next(q for q in saved_exam["questions"] if q["type"] == "text_input")
    check(bi["score"] == 0 and bi["correct_answer"] is None, "基础信息题保存时不计分、无正确答案")
    # 不再要求设置及格线：默认 pass_score=0 可直接发布
    r = C.post(f"/surveys/{eid}/publish", headers=H)
    expect(r, 200, "未设置及格线也可直接发布考试")
    r = C.put(f"/surveys/{eid}", json={"settings": {"pass_score": 30, "duration_minutes": 30, "show_score": True, "show_answer": True}}, headers=H)
    expect(r, 200, "更新考试设置（设置及格线 30）")
    # 允许及格线大于总分（不再有最低分数限制）
    r = C.put(f"/surveys/{eid}", json={"settings": {"pass_score": 999}}, headers=H)
    expect(r, 200, "允许设置任意及格线（不再限制上限）")
    r = C.put(f"/surveys/{eid}", json={"settings": {"pass_score": 30}}, headers=H)
    expect(r, 200, "恢复及格线为 30")

    # 公开结构不含答案
    pub_e = C.get(f"/public/surveys/{eslug}").json()
    check("correct_answer" not in pub_e["questions"][0] and "analysis" not in pub_e["questions"][0], "公开考试不含正确答案/解析")
    check("answer" not in pub_e["questions"][3]["config"]["blanks"][0], "公开填空题不含标准答案")
    check(pub_e["questions"][5]["type"] == "text_input" and pub_e["questions"][6]["type"] == "dropdown", "公开考试包含基础信息题型")

    # 开始作答
    r = C.post(f"/public/surveys/{eslug}/attempts")
    expect(r, 200, "开始考试")
    att = r.json()
    atoken = att["token"]
    check(att["deadline_at"] is not None and len(att["questions"]) == 7, "考试尝试含截止时间与题目")
    check([q["id"] for q in att["questions"]] == etq, "题目顺序正确")

    exam_answers = {
        str(etq[0]): eo2,            # 正确 +10
        str(etq[1]): [eo1],          # 漏选 0
        str(etq[2]): "true",         # 正确 +5
        str(etq[3]): {b1: "北京", b2: "made in china"},  # 两空都对 +10 -> 实际 10
        str(etq[4]): "我的简答",
        str(etq[5]): "张三",          # 基础信息：姓名（不计分）
        str(etq[6]): dept1,          # 基础信息：所属部门（不计分）
    }
    r = C.post(f"/public/surveys/{eslug}/submit", json={"token": atoken, "answers": exam_answers})
    expect(r, 200, "提交考试")
    res = r.json()
    check(res["status"] == "grading", "含主观题提交后为待阅卷")
    r = C.post(f"/public/surveys/{eslug}/submit", json={"token": atoken, "answers": exam_answers})
    expect(r, 400, "同一令牌不能重复提交")

    er = C.get(f"/public/responses/{atoken}/result").json()
    check(er["pending_grading"] is True and er["total_score"] == 25.0, f"待阅卷得分正确: {er}")
    # 填空题 all right = 10, single 10, true 5 => 25
    qfill = next(q for q in er["questions"] if q["id"] == etq[3])
    check(qfill["earned"] == 10.0 and qfill["is_correct"] is True, "填空题按空判分正确")
    check(qfill["correct_answer"]["blanks"][0]["answer"] == "北京", "结果页展示填空题正确答案")

    # 阅卷
    r = C.get(f"/surveys/{eid}/responses?status=grading", headers=H)
    expect(r, 200, "获取待阅卷列表")
    eitems = r.json()["items"]
    check(len(eitems) == 1, "待阅卷列表 1 条")
    erid = eitems[0]["id"]
    edetail = C.get(f"/surveys/{eid}/responses/{erid}", headers=H).json()
    essay_ans = next(a for a in edetail["answers"] if a["question_id"] == etq[4])
    r = C.post(f"/surveys/{eid}/responses/{erid}/grade",
               json={"grades": [{"question_id": etq[4], "score": 99, "comment": "x"}]}, headers=H)
    expect(r, 400, "超过满分被拒绝")
    r = C.post(f"/surveys/{eid}/responses/{erid}/grade",
               json={"grades": [{"question_id": etq[4], "score": 12, "comment": "回答不错"}]}, headers=H)
    expect(r, 200, "主观题阅卷")
    gd = r.json()
    check(gd["status"] == "graded" and gd["total_score"] == 37.0 and gd["passed"] is True, f"阅卷后总分/及格正确: {gd['status']} {gd['total_score']} {gd['passed']}")
    er2 = C.get(f"/public/responses/{atoken}/result").json()
    check(er2["graded"] is True and er2["total_score"] == 37.0 and er2["passed"] is True, "考生结果页显示最终成绩")
    check(any(q["id"] == etq[4] and q["comment"] == "回答不错" for q in er2["questions"]), "结果页含评语")

    # 考试统计
    est = C.get(f"/surveys/{eid}/stats", headers=H).json()
    check(est["overview"]["response_count"] == 1 and est["overview"]["pass_rate"] == 100.0, "考试统计正确")
    check(len(est["overview"]["score_distribution"]) == 5, "分数分布返回")

    # 已有答卷修改分值/答案触发重算
    s = C.get(f"/surveys/{eid}", headers=H).json()
    eq2 = s["questions"]
    eq2[0]["score"] = 20
    # 删除已用作正确答案的选项被拒绝
    badq = json.loads(json.dumps(eq2))
    badq[0]["config"]["options"] = [o for o in badq[0]["config"]["options"] if o["id"] != eo2]
    r = C.put(f"/surveys/{eid}/design", json={"questions": badq}, headers=H)
    expect(r, 400, "删除已被作答/作为答案的选项被拒绝")
    r = C.put(f"/surveys/{eid}/design", json={"questions": eq2}, headers=H)
    expect(r, 200, "已有答卷时修改分值")
    er3 = C.get(f"/public/responses/{atoken}/result").json()
    check(er3["total_score"] == 47.0, f"修改分值后自动重算总分: {er3['total_score']}")
    r = C.put(f"/surveys/{eid}", json={"settings": {"pass_score": 48}}, headers=H)
    expect(r, 200, "调整及格线")
    er4 = C.get(f"/public/responses/{atoken}/result").json()
    check(er4["passed"] is False, "调整及格线后及格状态重算")

    # 考试导出
    r = C.get(f"/surveys/{eid}/export?format=xlsx", headers=H)
    expect(r, 200, "考试导出 xlsx")

    # ---------- 网页类型（整份 HTML 内容，存 survey_pages 表） ----------
    r = C.post("/surveys", json={"type": "webpage"}, headers=H)
    expect(r, 200, "创建网页")
    w = r.json()
    wid, wslug = w["id"], w["slug"]
    r = C.get(f"/surveys/{wid}/page", headers=H)
    expect(r, 200, "获取网页 HTML 内容（初始为空）")
    check(r.json()["html"] == "" and r.json()["max_bytes"] == 1048576, "网页内容初始为空且上限 1MB")
    # 旧的区块式设计接口对网页类型不再可用
    r = C.put(f"/surveys/{wid}/design", json={"questions": [{"type": "heading", "title": "x"}]}, headers=H)
    expect(r, 400, "网页类型不再支持区块式设计保存")
    # 未填写 HTML 时不可发布
    r = C.post(f"/surveys/{wid}/publish", headers=H)
    expect(r, 400, "HTML 为空时发布被拒绝")
    page_html = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>测试网页</title><style>h1{color:#5452d6}</style></head>"
        '<body><h1 id="title">surveyStar 展示页</h1><p>完整 HTML 内容</p>'
        "<script>document.getElementById('title').dataset.script='ok';</script></body></html>"
    )
    r = C.put(f"/surveys/{wid}/page", json={"html": page_html}, headers=H)
    expect(r, 200, "保存网页 HTML 内容")
    pj = r.json()
    check(pj["char_count"] == len(page_html) and pj["byte_size"] == len(page_html.encode("utf-8")), "返回字符数与字节数正确")
    r = C.put(f"/surveys/{wid}/page", json={"html": "x" * (1024 * 1024 + 1)}, headers=H)
    expect(r, 400, "HTML 超过 1MB 上限被拒绝")
    r = C.post(f"/surveys/{wid}/publish", headers=H)
    expect(r, 200, "发布网页")
    pw = C.get(f"/public/surveys/{wslug}")
    expect(pw, 200, "公开访问网页元信息")
    check(pw.json()["type"] == "webpage" and pw.json()["questions"] == [], "网页类型元信息正确")
    r = C.get(f"/public/surveys/{wslug}/html")
    expect(r, 200, "公开获取网页 HTML")
    check(r.headers["content-type"].startswith("text/html"), "网页 HTML 以 text/html 返回")
    check(r.text == page_html, "公开返回的 HTML 与保存内容完全一致")
    r = C.post(f"/public/surveys/{wslug}/submit", json={"answers": {}})
    expect(r, 400, "网页类型不可提交")
    r = C.get(f"/surveys/{wid}/page", headers=H)
    check(r.json()["html"] == page_html, "创建者可读取已保存的 HTML 内容")
    # 复制网页会复制 HTML 内容
    r = C.post(f"/surveys/{wid}/duplicate", headers=H)
    expect(r, 200, "复制网页问卷")
    dup_web_id = r.json()["id"]
    r = C.get(f"/surveys/{dup_web_id}/page", headers=H)
    check(r.json()["html"] == page_html, "复制网页时同步复制 HTML 内容")

    # ---------- 关闭 / 重开 / 删除 ----------
    r = C.post(f"/surveys/{wid}/close", headers=H)
    expect(r, 200, "关闭问卷")
    expect(C.get(f"/public/surveys/{wslug}"), 404, "关闭后公开访问提示不可用")
    r = C.post(f"/public/surveys/{wslug}/submit", json={"answers": {}})
    check(r.status_code in (400, 404), "关闭后不可提交")
    r = C.post(f"/surveys/{wid}/reopen", headers=H)
    expect(r, 200, "重新发布")
    expect(C.delete(f"/surveys/{wid}", headers=H), 200, "无答卷问卷可删除")

    # 列表分页与筛选
    r = C.get("/surveys?type=exam&keyword=期末", headers=H)
    expect(r, 200, "问卷列表筛选")
    check(r.json()["total"] == 1, "列表筛选结果正确")

    # AI 点数初始状态
    r = C.get("/ai-points/account", headers=H)
    expect(r, 200, "AI 点数账户")
    check(r.json()["balance"] == 0, "初始余额为 0")
    r = C.get("/ai-points/transactions", headers=H)
    expect(r, 200, "AI 点数流水")
    check(r.json()["total"] == 0, "初始流水为空")

    # 修改密码
    expect(C.put("/auth/password", json={"old_password": "wrong", "new_password": "newpass123"}, headers=H), 400, "原密码错误被拒绝")
    expect(C.put("/auth/password", json={"old_password": "pass123456", "new_password": "newpass123"}, headers=H), 200, "修改密码成功")
    expect(C.post("/auth/login", json={"username": uname, "password": "newpass123"}), 200, "新密码登录成功")

    print("\nALL TESTS PASSED")
    print("USER_IDS:", ",".join(map(str, created_user_ids)))
    print("SURVEY_IDS:", ",".join(map(str, [sid, eid, dup["id"] if isinstance(dup.get("id"), int) else 0])))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("[ERROR]", repr(exc))
        raise
