"""Agent 端到端测试（需要 backend :8000 / mcp :8200 / agent :8300 已启动）。

用法：
  cd agent && uv run python scripts/e2e_test.py          # 基础链路（帮助问答 + 会话 CRUD + 记忆）
  cd agent && uv run python scripts/e2e_test.py --full   # 额外验证子代理创建问卷 + ask_user + 发布审批（较慢，消耗额度）
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

AGENT_API = "http://127.0.0.1:8300/agent-api"
BACKEND_API = "http://127.0.0.1:8000/api/v1"


def _login(client: httpx.Client, username: str = "demo", password: str = "demo123456") -> tuple[str, dict]:
    r = client.post(f"{BACKEND_API}/auth/login", json={"username": username, "password": password})
    r.raise_for_status()
    tok = r.json()["access_token"]
    return tok, {"Authorization": f"Bearer {tok}"}


def _stream(client: httpx.Client, path: str, headers: dict, body: dict, timeout: float = 420.0) -> dict:
    out: dict = {"events": [], "text": "", "thinking": "", "interactions": [], "run_done": None, "citations": [], "artifacts": []}
    with client.stream("POST", AGENT_API + path, headers=headers, json=body, timeout=timeout) as resp:
        if resp.status_code != 200:
            raise AssertionError(f"POST {path} -> HTTP {resp.status_code}: {resp.read().decode()[:400]}")
        ev = None
        for line in resp.iter_lines():
            if line.startswith("event: "):
                ev = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
                out["events"].append(ev)
                if ev == "text_delta":
                    out["text"] += data.get("delta", "")
                elif ev == "thinking_delta":
                    out["thinking"] += data.get("delta", "")
                elif ev == "citation":
                    out["citations"].extend(data.get("citations") or [])
                elif ev == "artifact":
                    out["artifacts"].append(data.get("artifact"))
                elif ev == "interaction_request":
                    out["interactions"].append(data)
                elif ev == "run_done":
                    out["run_done"] = data
                    break
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="包含子代理/ask_user/审批链路（较慢）")
    args = parser.parse_args()

    client = httpx.Client(trust_env=False, timeout=60)
    health = client.get(f"{AGENT_API}/health").json()
    print("[1] health:", health)
    assert health.get("status") == "ok"

    tok, headers = _login(client)
    acct = client.get(f"{BACKEND_API}/ai-points/account", headers=headers).json()
    print("[2] balance:", acct.get("balance"))
    if int(acct.get("balance") or 0) < 1:
        print("!! demo 账号 AI 点数不足，请先给 demo 充值/增加点数")
        sys.exit(1)

    # 会话 CRUD
    t = client.post(f"{AGENT_API}/threads", headers=headers, json={}).json()
    tid = t["id"]
    print("[3] created thread:", tid)
    renamed = client.patch(f"{AGENT_API}/threads/{tid}", headers=headers, json={"title": "e2e 测试会话"}).json()
    assert renamed["title"] == "e2e 测试会话"
    threads = client.get(f"{AGENT_API}/threads", headers=headers, params={"limit": 10}).json()
    assert any(x["id"] == tid for x in threads["items"])
    msg_list = client.get(f"{AGENT_API}/threads/{tid}/messages", headers=headers).json()
    assert msg_list["items"] == []

    # 帮助问答（RAG）
    t0 = time.time()
    res = _stream(client, f"/threads/{tid}/chat", headers, {"message": "如何发布问卷并获取分享链接？"})
    print(f"[4] rag chat done in {time.time() - t0:.1f}s status={res['run_done'] and res['run_done'].get('status')}")
    print("    events:", sorted(set(res["events"])))
    assert res["run_done"] and res["run_done"]["status"] == "completed"
    assert "text_delta" in res["events"] and res["text"].strip()
    assert "tool_start" in res["events"] and "tool_end" in res["events"]
    assert "citation" in res["events"] and res["citations"], "期望 search_help 产生 citation 事件"
    print("    text head:", res["text"].strip().replace("\n", " ")[:100])
    print("    citations:", [c["title"] for c in res["citations"][:3]])

    detail = client.get(f"{AGENT_API}/threads/{tid}", headers=headers).json()
    assert detail["thread"]["title"] == "e2e 测试会话"  # 手动标题不被自动覆盖
    msgs = client.get(f"{AGENT_API}/threads/{tid}/messages", headers=headers).json()
    assert len(msgs["items"]) == 2 and msgs["items"][1]["role"] == "assistant"
    assert msgs["items"][1]["usage"]["total_tokens"] > 0

    # 记忆接口
    mem = client.get(f"{AGENT_API}/memory", headers=headers).json()
    assert mem["enabled"] is True
    client.delete(f"{AGENT_API}/memory/notes", headers=headers)

    if args.full:
        print("[5] full flow: ask_user + 子代理创建问卷 + 发布审批 ...")
        tid2 = client.post(f"{AGENT_API}/threads", headers=headers, json={}).json()["id"]
        res = _stream(
            client,
            f"/threads/{tid2}/chat",
            headers,
            {"message": "请帮我创建一份简单的「活动报名」问卷，先问我关键问题再创建。"},
        )
        rounds = 0
        while not res["run_done"] and res["interactions"] and rounds < 4:
            rounds += 1
            inter = res["interactions"][0]
            kind = inter["kind"]
            print(f"    interaction: {kind} source={inter.get('source_agent')}")
            if kind == "ask_user":
                answers = {}
                for q in inter["payload"].get("questions", []):
                    opts = q.get("options") or []
                    answers[q["id"]] = {"selected": [opts[0]["value"]] if opts else [], "other": ""}
                res = _stream(client, f"/threads/{tid2}/resume", headers, {"interaction_id": inter["interaction_id"], "action": "submit", "answers": answers})
            elif kind == "approval":
                res = _stream(client, f"/threads/{tid2}/resume", headers, {"interaction_id": inter["interaction_id"], "action": "approve"})
            else:
                break
        assert res["run_done"] and res["run_done"]["status"] == "completed", "full flow 未正常完成"
        artifacts = client.get(f"{AGENT_API}/threads/{tid2}/artifacts", headers=headers).json()["items"]
        print("    artifacts:", [(a["survey_id"], a["title"], a["status"]) for a in artifacts])
        assert artifacts, "期望产生问卷产物"

    # 清理测试会话
    for x in (tid,):
        client.delete(f"{AGENT_API}/threads/{x}", headers=headers)
    print("E2E PASSED")


if __name__ == "__main__":
    main()
