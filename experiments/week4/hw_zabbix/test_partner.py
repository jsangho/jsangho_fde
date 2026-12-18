"""가게·라이더 연락 Agent 테스트 (LLM·docker 없음). 실행: python test_partner.py

parties_query.py(컨테이너 안 조회)의 출력 모양으로 만든 가짜 조회로 A2A 답(사유별 연락 대상과 문구)이 맞는지 본다.
parties_query.py 자체는 hermes 실제 기록으로 확인했다(README "가게·라이더 연락 Agent").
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

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "a2a"))
tmp = Path(tempfile.mkdtemp(prefix="hw_partner_"))
os.environ["LEAD_TRACE"] = ""


def o(oid, sid, rid, created, reasons, amount=10000, status="취소", **t):
    return {"order_id": oid, "store_id": sid, "store": {"S-01": "골목김밥 연남점", "S-02": "불맛짬뽕 망원점",
                                                         "S-04": "새벽치킨 서교점"}[sid],
            "rider_id": rid, "amount": amount, "created_at": created, "status": status, "reasons": reasons,
            "dispatch_fail_at": t.get("fail"), "picked_at": t.get("picked"), "delivered_at": t.get("done"),
            "canceled_at": t.get("canceled")}


W = lambda a, b: {"start": f"2026-12-15T{a}:00+09:00", "end": f"2026-12-15T{b}:00+09:00"}  # noqa: E731
DATA = {
    "177": {"eventid": "177", "cause": "store", "cause_label": "가게 접수 오류", "state": "resolved",
            "window": W("12:48", "12:53"),
            "orders": [o("O-1", "S-04", "R-01", "2026-12-15T12:48:13+09:00", ["가게 접수 실패"], 12000),
                       o("O-2", "S-04", "R-02", "2026-12-15T12:51:00+09:00", ["가게 접수 실패"], 20000),
                       o("O-3", "S-01", "R-03", "2026-12-15T12:49:00+09:00", ["가게 접수 실패"], 9000)]},
    "173": {"eventid": "173", "cause": "dispatch", "cause_label": "배차 지연", "state": "resolved",
            "window": W("12:35", "12:45"),
            "orders": [o("O-4", "S-02", "R-12", "2026-12-15T12:34:50+09:00", ["배차 지연"], status="배달 완료",
                         fail="2026-12-15T12:35:10+09:00", picked="2026-12-15T12:44:10+09:00",
                         done="2026-12-15T12:44:30+09:00"),
                       o("O-5", "S-02", "R-12", "2026-12-15T12:36:00+09:00", ["배차 지연"], status="배달 완료",
                         fail="2026-12-15T12:37:00+09:00", picked="2026-12-15T12:40:00+09:00"),
                       o("O-6", "S-01", "R-05", "2026-12-15T12:40:00+09:00", ["배차 지연"], status="조리 시작",
                         fail="2026-12-15T12:41:00+09:00")]},
    "174": {"eventid": "174", "cause": "payment", "cause_label": "결제 오류", "state": "resolved",
            "window": W("12:38", "12:42"),
            "orders": [o("O-7", "S-04", "R-07", "2026-12-15T12:38:10+09:00", ["결제 실패", "장애 취소"]),
                       o("O-8", "S-04", "R-08", "2026-12-15T12:39:10+09:00", ["결제 실패", "장애 취소"]),
                       o("O-9", "S-02", "R-09", "2026-12-15T12:40:10+09:00", ["결제 실패", "장애 취소"])]},
    "175": {"eventid": "175", "cause": "payment", "cause_label": "결제 오류", "state": "open"},
    "999": {"eventid": "999", "error": "장애 없음: 999"},
}
fake = tmp / "parties.sh"
(tmp / "data.json").write_text(json.dumps(DATA, ensure_ascii=False), encoding="utf-8")
fake.write_text(f'#!/usr/bin/env bash\n{sys.executable} -c "import json,sys; d=json.load(open(\'{tmp}/data.json\'));'
                ' print(json.dumps([d[x] for x in sys.argv[1:]], ensure_ascii=False))" "$@"\n', encoding="utf-8")
fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
os.environ["PARTIES_CMD"] = str(fake)

import lead_mcp as L  # noqa: E402
import partner_server as P  # noqa: E402

s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
srv = uvicorn.Server(uvicorn.Config(P.build_app(port), host="127.0.0.1", port=port, log_level="warning"))
threading.Thread(target=srv.run, daemon=True).start()
for _ in range(50):
    try:
        httpx.get(f"http://127.0.0.1:{port}/")
        break
    except httpx.HTTPError:
        time.sleep(0.1)
os.environ["AGENT_URLS"] = f"http://127.0.0.1:{port}"
ask = lambda msg: asyncio.run(L.ask_agent_impl("가게·라이더 연락", msg))  # noqa: E731

assert asyncio.run(L.list_agents_impl())[0]["name"] == "Partner Contact Agent"

# 가게 접수 오류: 가게별(많은 순), 금액, 시간, 문구. 라이더는 연락 필요 없음
a = ask("장애 177 연락할 곳")
assert "장애 177 · 가게 접수 오류 (12-15 12:48~12:53), 피해 주문 3건" in a, a
assert "연락할 가게 2곳" in a and "  - 새벽치킨 서교점(S-04): 취소 2건, 주문 금액 32,000원, 12:48~12:51 주문" in a
assert a.index("새벽치킨") < a.index("골목김밥") and "단말에 새 주문이 정상으로" in a and "라이더: 연락 필요 없음" in a

# 배차 지연: 지연 시간(배차 실패 → 픽업), 아직 픽업 안 된 주문, 가게·라이더
a = ask("장애 173")
assert "배차 실패부터 픽업까지: 평균 6분, 최대 9분" in a, a
assert "아직 픽업 안 된 주문 1건: O-6" in a
assert "  - 불맛짬뽕 망원점(S-02): 지연 2건" in a and "연락할 라이더 2명 (그 주문을 맡은 라이더, 많은 순 2명): R-12 2건, R-05 1건" in a
assert "라이더 연락 문구" in a and "배차 서버 장애로 기록돼" in a

# 결제 오류: 연락 필요 없음, 참고로 가게별 놓친 주문
a = ask("장애 174")
assert "연락 필요 없음: 결제 단계에서 취소돼" in a and "새벽치킨 서교점 2건, 불맛짬뽕 망원점 1건" in a, a

# 여러 개, 진행 중, 없는 번호, 번호 없음
a = ask("장애 175, 999")
assert "장애 175 · 결제 오류: 아직 복구 전" in a and "장애 999: 장애 없음: 999" in a and "연락은 운영팀이" in a
assert ask("연락할 가게 알려줘").startswith("장애 번호를 알려 주세요")

# 조회 실패는 이유를 돌려준다
fake.write_text("#!/usr/bin/env bash\necho 'docker 없음' >&2; exit 1\n", encoding="utf-8")
a = ask("장애 177")
assert "조회하지 못했어요" in a and "docker 없음" in a, a

# 실제 조회는 컨테이너 안에서 parties_query.py를 stdin으로 돌린다
os.environ.pop("PARTIES_CMD")
calls = []


async def fake_exec(*cmd, **kw):
    calls.append(cmd)
    raise OSError("시험: 실행 안 함")

orig = asyncio.create_subprocess_exec
P.asyncio.create_subprocess_exec = fake_exec
try:
    asyncio.run(P.query(["173"]))
except OSError:
    pass
P.asyncio.create_subprocess_exec = orig
assert calls[0] == ("docker", "exec", "-i", "hwzbx-order-api", "python", "-", "173"), calls

srv.should_exit = True
print("모두 통과")
