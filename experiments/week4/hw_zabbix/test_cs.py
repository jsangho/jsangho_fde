"""고객 안내 Agent 테스트 (LLM 없음). 실행: python test_cs.py

보상 화면 API를 가짜로 바꾸고, Claude 대신 받은 질문을 돌려주는 가짜 명령을 쓴다.
장애 번호 → 알림 문구·발송 상태(규칙), 고객 번호·이름 → 그 고객의 사실과 초안 요청이 맞는지 본다.
"""
import asyncio
import copy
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
tmp = Path(tempfile.mkdtemp(prefix="hw_cs_"))
fake = tmp / "ask.sh"
fake.write_text('#!/usr/bin/env bash\necho "가짜 초안: $1"\n', encoding="utf-8")
fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
os.environ["CS_ASK_CMD"] = str(fake)
os.environ["LEAD_TRACE"] = ""

import cs_server as S  # noqa: E402
import lead_mcp as L  # noqa: E402

POLICY = {"send_hold_sec": 300, "coupon_valid_days": 7}


def cust(cid, name, **kw):
    base = {"customer_id": cid, "name": name, "orders": ["O-1"], "reasons": ["배차 지연"], "overlaps": [],
            "order_details": [{"order_id": "O-1", "store": "골목김밥 연남점", "menu": "참치김밥 외 1개", "amount": 31000}],
            "amount": 2000, "rewarded": False, "covered": False, "excluded": None, "status": "지급 전", "rewarded_at": None}
    return {**base, **kw}


P173 = {"incident": {"eventid": "173"}, "cause_label": "배차 지연", "coupon": 2000, "qualifies": True,
        "state": "resolved", "policy": POLICY, "remaining": 1, "excluded_count": 1,
        "window": {"start": "2026-12-15T12:35:10+09:00", "end": "2026-12-15T12:45:00+09:00"},
        "notice": {"title": "배달이 늦어 죄송해요",
                   "text": "12시 35분쯤 라이더 배정이 늦어져 배달이 늦었어요. 2,000원 쿠폰을 드렸어요. 7일 안에 쓸 수 있어요."},
        "customers": [cust("C-031", "오우진", overlaps=[{"label": "결제 오류", "coupon": 3000}]),
                      cust("C-040", "김하늘", rewarded=True, status="발송됨", rewarded_at="2026-12-15T13:10:00+09:00"),
                      cust("C-041", "박서준", rewarded=True, status="발송 대기", rewarded_at="2026-12-18T10:00:00+09:00"),
                      cust("C-042", "이도윤", excluded={"reason": "부정 사용 의심"}),
                      cust("C-043", "최유나", amount=0, covered=True)]}
P174 = copy.deepcopy(P173)
P174.update(incident={"eventid": "174"}, cause_label="결제 오류", coupon=3000, excluded_count=0, remaining=1,
            notice={"title": "결제 오류로 불편을 드려 죄송해요", "text": "12시 38분쯤 결제가 되지 않았던 주문에 3,000원 쿠폰을 드렸어요."},
            window={"start": "2026-12-15T12:38:10+09:00", "end": "2026-12-15T12:42:20+09:00"},
            customers=[cust("C-031", "오우진", amount=3000, reasons=["결제 실패", "장애 취소"])])
P175 = {"incident": {"eventid": "175"}, "cause_label": "결제 오류", "state": "open"}
PLANS = {"173": P173, "174": P174, "175": P175}
LIST = [{"eventid": "175", "resolved": False}, {"eventid": "174", "resolved": True, "qualifies": True},
        {"eventid": "173", "resolved": True, "qualifies": True}]


async def plan(request):
    p = PLANS.get(request.path_params["eid"])
    return JSONResponse(p) if p else JSONResponse({"detail": "없음"}, status_code=404)


async def plans(request):
    return JSONResponse(LIST)


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


servers, cport, sport = [], free_port(), free_port()
console = Starlette(routes=[Route("/console/api/incidents", plans), Route("/console/api/incidents/{eid}", plan)])
for app, port in ((console, cport), (S.build_app(sport), sport)):
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    servers.append(srv)
for port in (cport, sport):
    for _ in range(50):
        try:
            httpx.get(f"http://127.0.0.1:{port}/")
            break
        except httpx.HTTPError:
            time.sleep(0.1)
os.environ["CONSOLE_URL"] = f"http://127.0.0.1:{cport}"
os.environ["AGENT_URLS"] = f"http://127.0.0.1:{sport}"
ask = lambda agent, msg: asyncio.run(L.ask_agent_impl(agent, msg))  # noqa: E731

# 1) 카드
rows = asyncio.run(L.list_agents_impl())
assert rows[0]["name"] == "Customer Notice Agent" and rows[0]["skills"][0]["name"] == "고객 안내"

# 2) 장애 번호 → 알림 문구와 발송 상태 (규칙, LLM 안 부름)
a = ask("고객 안내", "장애 173, 175, 999 고객 알림")
assert "장애 173 · 배차 지연: 받을 고객 5명, 쿠폰 2,000원" in a, a
assert "- 알림 제목: 배달이 늦어 죄송해요" in a and "2,000원 쿠폰을 드렸어요. 7일 안에" in a
assert "발송됨 1명, 발송 대기 1명(승인 뒤 5분 안에는 멈출 수 있음), 아직 승인 전 1명, 제외 1명, 겹친 장애에서 이미 받아 안 보냄 1명" in a
assert "장애 175 · 결제 오류: 아직 복구 전" in a and "장애 999: 없는 장애 번호" in a and "가짜 초안" not in a
assert "보상 화면에서 승인해야" in a

# 3) 고객 번호 + 문의 → 그 고객의 사실(여러 장애) + 초안 요청
a = ask("Customer Notice Agent", "C-031 고객이 쿠폰이 안 왔다고 문의했어. 답변 초안 써줘")
assert "고객 오우진(C-031)의 사실:" in a, a
assert "- 장애 174 · 결제 오류 (실제 피해 12-15 12:38~12:42): 피해 결제 실패, 장애 취소" in a
assert "쿠폰 3,000원 (유효 7일), 상태: 아직 승인 전" in a
assert "- 장애 173 · 배차 지연 (실제 피해 12-15 12:35~12:45)" in a and "겹친 장애: 결제 오류 3000원" in a
assert "골목김밥 연남점 참치김밥 외 1개 31,000원" in a
assert "가짜 초안: 고객 문의(상담원이 받은 내용): C-031 고객이 쿠폰이 안 왔다고" in a and "보내지 않았어요" in a
# 이름으로도 찾는다, 상태별 문구
a = ask("고객 안내", "장애 173 김하늘 님 문의: 쿠폰 어디서 봐요?")
assert "고객 김하늘(C-040)" in a and "상태: 발송됨(2026-12-15T13:10:00+09:00 승인)" in a, a
a = ask("고객 안내", "장애 173 C-042, C-043 문의")
assert "지급에서 제외됨(사유: 부정 사용 의심)" in a and "겹친 장애에서 이미 보상받아 이 장애로는 보내지 않음" in a
# 대상이 아닌 고객
a = ask("고객 안내", "장애 174 C-040 고객 문의")
assert "C-040: 장애 174의 보상 대상이 아니에요" in a, a
# 아무 것도 없으면 안내
assert "장애 번호나 고객" in ask("고객 안내", "고객 문의가 왔어")

# 4) 초안 명령이 실패해도 사실은 준다
fake.write_text('#!/usr/bin/env bash\necho "로그인 필요"; exit 1\n', encoding="utf-8")
a = ask("고객 안내", "C-031 문의")
assert "(초안 작성 실패, 종료 코드 1" in a and "고객 오우진(C-031)의 사실" in a

# 5) 실제 명령: 질문은 -p 바로 뒤, 도구 없음, 한 턴
os.environ.pop("CS_ASK_CMD")
cmd = S.ask_cmd("질문")
assert cmd[1:3] == ["-p", "질문"] and cmd[cmd.index("--tools") + 1] == "" and cmd[cmd.index("--max-turns") + 1] == "1"

for srv in servers:
    srv.should_exit = True
print("모두 통과")
