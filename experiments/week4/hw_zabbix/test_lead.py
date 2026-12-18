"""총괄 Agent 연결 테스트 (LLM 없음). 실행: python test_lead.py

하위 에이전트 세 개(장애 조사 = 가짜 ask.sh, 보상·배포 = 규칙)를 로컬 포트에 띄우고,
보상 화면 API와 배포 전 확인은 가짜로 바꾼다. 총괄 Agent의 MCP 도구(list_agents, ask_agent)가
Agent Card를 읽고 A2A로 맡겨 답을 받는지, 규칙 에이전트의 답이 맞는지 본다.
"""
import asyncio
import json
import os
import socket
import stat
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "a2a"))
tmp = Path(tempfile.mkdtemp(prefix="hw_lead_"))
fake_ask = tmp / "ask.sh"
fake_ask.write_text('#!/usr/bin/env bash\necho "가짜 조사 결과: $1"\n', encoding="utf-8")
fake_check = tmp / "check.sh"


def set_check(body: str) -> None:
    fake_check.write_text("#!/usr/bin/env bash\n" + body + "\n", encoding="utf-8")
    fake_check.chmod(fake_check.stat().st_mode | stat.S_IEXEC)


for f in (fake_ask,):
    f.chmod(f.stat().st_mode | stat.S_IEXEC)
set_check("echo 멈춤; echo '열린 장애: 결제 실패율이 2분 넘게 50%를 넘음'")
os.environ["ASK_CMD"] = str(fake_ask)
os.environ["DEPLOY_CHECK_CMD"] = str(fake_check)
os.environ["LEAD_TRACE"] = str(tmp / "trace.jsonl")

import investigator_server as inv  # noqa: E402
import lead_mcp as L  # noqa: E402
import rule_agents as R  # noqa: E402

# 가짜 보상 화면 API (실제 173·174 응답에서 필요한 칸만)
PLAN_173 = {"incident": {"eventid": "173", "severity": 4, "duration_sec": 440, "resolved": True},
            "cause_label": "배차 지연", "coupon": 2000, "qualifies": True, "state": "resolved",
            "window": {"start": "2026-12-15T12:35:10+09:00", "end": "2026-12-15T12:45:00+09:00"},
            "orders": 59, "total": 114000, "tier": "T2", "remaining": 57, "excluded_count": 0,
            "customers": [{"rewarded": False, "covered": False, "excluded": None, "amount": 2000}] * 57,
            "approvals": [], "holds": [], "elsewhere": [], "overlap_policy": "per_incident",
            "overlapping": [{"eventid": "174", "label": "결제 오류", "coupon": 3000}], "overlap_customers": 3}
PLAN_174 = {**PLAN_173, "incident": {**PLAN_173["incident"], "eventid": "174"}, "cause_label": "결제 오류",
            "coupon": 3000, "orders": 23, "total": 63000, "tier": "T1", "remaining": 0,
            "customers": [{"rewarded": True, "covered": False, "excluded": None, "amount": 3000}] * 21, "overlapping": [],
            "approvals": [{"state": "발송 대기"}]}
PLAN_175 = {"incident": {"eventid": "175", "resolved": False}, "cause_label": "결제 오류", "state": "open"}
LIST = [{"eventid": "177", "cause_label": "가게 접수 오류", "start": "2026-12-15T12:50:40+09:00", "resolved": True,
         "qualifies": True, "customers": 46, "total": 230000, "tier": "T2", "remaining": 46},
        {"eventid": "175", "cause_label": "결제 오류", "start": "2026-12-15T13:00:00+09:00", "resolved": False}]


async def plan(request):
    eid = request.path_params["eid"]
    p = {"173": PLAN_173, "174": PLAN_174, "175": PLAN_175}.get(eid)
    return JSONResponse(p) if p else JSONResponse({"detail": "장애 없음"}, status_code=404)


async def plans(request):
    return JSONResponse(LIST)


console = Starlette(routes=[Route("/console/api/incidents", plans), Route("/console/api/incidents/{eid}", plan)])


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def serve(app) -> tuple[uvicorn.Server, str]:
    port = free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            httpx.get(url + "/")
            break
        except httpx.HTTPError:
            time.sleep(0.1)
    return srv, url


servers = []
s, curl = serve(console)
servers.append(s)
os.environ["CONSOLE_URL"] = curl
ports = [free_port() for _ in range(3)]
apps = [inv.build_app(ports[0]), R.build_app(R.reward_card(ports[1]), R.RewardExecutor()),
        R.build_app(R.deploy_card(ports[2]), R.DeployExecutor())]
for port, app in zip(ports, apps):
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    servers.append(srv)
for port in ports:
    for _ in range(50):
        try:
            if httpx.get(f"http://127.0.0.1:{port}/.well-known/agent-card.json").status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.1)
dead = f"http://127.0.0.1:{free_port()}"
os.environ["AGENT_URLS"] = ",".join(f"http://127.0.0.1:{p}" for p in ports) + "," + dead
run = asyncio.run

# 1) 장애 번호 찾기: 시각(12:35)은 무시
assert R.incident_ids("12:35쯤 장애 173, #174 그리고 177번은?") == ["173", "174", "177"]
assert R.incident_ids("12:35쯤 결제 경보가 떴어") == []
assert R.incident_ids("장애 번호 173 보상안") == ["173"]
assert R.incident_ids("장애 173, 174, 999 보상안") == ["173", "174", "999"]
assert R.incident_ids("12시 35분쯤 3명, 2,000원, 80%") == []
assert R.incident_ids("2026-12-18 12시 35분쯤, 12/15 장애 173") == ["173"]

# 2) list_agents: 세 에이전트의 카드, 꺼진 주소는 오류 줄
rows = run(L.list_agents_impl())
names = [r.get("name") for r in rows]
assert names[:3] == ["Incident Investigator Agent", "Reward Agent", "Deploy Agent"], names
assert rows[3]["url"] == dead and "연결하지 못함" in rows[3]["error"]
assert rows[1]["skills"][0]["name"] == "보상안" and rows[2]["skills"][0]["name"] == "배포 판단"

# 3) 보상 Agent: 장애 번호 → 보상안 (서버 숫자 그대로, 승인 방법, 겹침, 지급 안 함)
a = run(L.ask_agent_impl("보상안", "장애 173, 174, 175, 999 보상안 알려줘"))
assert "장애 173 · 배차 지연: 실제 피해 시간 12:35:10~12:45:00, 피해 주문 59건" in a, a
assert "고객 57명, 고객당 쿠폰 2,000원, 합계 114,000원" in a and "PIN" in a
assert "지급 0명, 남음 57명" in a and "장애 174 결제 오류" in a and "두 장애에 모두 걸린 고객 3명" in a
assert "장애마다 따로 보상" in a
assert "장애 174 · 결제 오류" in a and "규칙 승인(T1)" in a and "지급 21명, 남음 0명" in a and "발송 대기 중인 승인 1건" in a
assert "장애 175 · 결제 오류: 아직 복구되지 않아" in a and "장애 999: 없는 장애 번호" in a
assert "지급은 사람이" in a
assert "여러 장애 합계(장애 173, 장애 174): 보상안 177,000원, 아직 지급 안 한 금액 114,000원, 남은 고객 57명" in a, a
# 번호가 없으면 최근 장애 목록
a = run(L.ask_agent_impl("Reward Agent", "최근 장애 보상 현황"))
assert "장애 177 · 가게 접수 오류 · 시작 12-15 12:50:40 · 고객 46명 230,000원 T2, 남음 46명" in a, a
assert "장애 175 · 결제 오류 · 시작 12-15 13:00:00 · 진행 중" in a

# 4) 배포 Agent: 멈춤 → 이유, 통과, 확인 실패
a = run(L.ask_agent_impl("배포 판단", "지금 배포해도 돼?"))
assert a.startswith("배포 전 확인: 멈춤") and "- 열린 장애: 결제 실패율" in a and "배포하지 않아요" in a, a
set_check("echo 통과")
a = run(L.ask_agent_impl("Deploy Agent", "지금 배포해도 돼?"))
assert a.startswith("배포 전 확인: 통과") and "배포해도 돼요" in a, a
set_check("echo 'HTTP Request: POST ...' >&2; echo 통과")  # stderr 로그는 판정에 섞지 않는다
assert run(L.ask_agent_impl("Deploy Agent", "x")).startswith("배포 전 확인: 통과")
set_check("echo 'Zabbix에 연결 못함' >&2; exit 1")
a = run(L.ask_agent_impl("Deploy Agent", "지금 배포해도 돼?"))
assert a.startswith("배포 전 확인을 하지 못했어요(종료 코드 1)") and "Zabbix" in a, a

# 5) 장애 조사 Agent: 받은 질문이 그대로 간다(가짜 ask.sh)
a = run(L.ask_agent_impl("장애 조사", "장애 173 원인과 피해"))
assert a == "가짜 조사 결과: 장애 173 원인과 피해", a

# 6) 없는 에이전트, 보상 화면 API가 꺼졌을 때
assert "찾지 못했어요" in run(L.ask_agent_impl("Payment Agent", "x"))
os.environ["CONSOLE_URL"] = dead
assert "보상 화면 API를 읽지 못했어요" in run(L.ask_agent_impl("보상안", "장애 173"))

# 7) 기록: ask_agent 부를 때마다 한 줄 (ask_lead.sh가 끝에 보여 준다)
tr = [json.loads(x) for x in (tmp / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
assert [t["agent"] for t in tr] == ["Reward Agent", "Reward Agent", "Deploy Agent", "Deploy Agent", "Deploy Agent", "Deploy Agent",
                                    "Incident Investigator Agent", "Payment Agent", "Reward Agent"], tr
assert tr[7]["ok"] is False and all(isinstance(t["sec"], float) for t in tr)

for srv in servers:
    srv.should_exit = True
print("모두 통과")
