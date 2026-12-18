"""보상 화면의 '총괄 보고 받기' 테스트 (LLM 없음). 실행: python test_leadbutton.py

호스트의 총괄 실행 서버(a2a/lead_server.py)를 로컬 포트에 띄우고 ask_lead.sh 대신 가짜 명령을 쓴다.
보상 화면 API(console_api)가 그 서버에 맡기고, 공개 주소는 막고, 한 번에 하나만 돌리는지 본다.
"""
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
tmp = Path(tempfile.mkdtemp(prefix="hw_leadbtn_"))
os.environ["ORDER_DATA_DIR"] = str(tmp / "data")
os.environ["LEAD_RUNS"] = str(tmp / "lead_runs.jsonl")
fake = tmp / "ask_lead.sh"
fake.write_text('#!/usr/bin/env bash\nsleep 1\necho "Warning: no stdin data received in 3s, proceeding"\n'
                'echo "## 장애 요약"\necho "- 질문: $1"\necho\n'
                'echo "---- 총괄 Agent가 맡긴 일 (A2A, 1초) ----"\necho "1. → Reward Agent (0.3초): 장애 173 보상안"\n',
                encoding="utf-8")
fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
os.environ["LEAD_CMD"] = str(fake)

import lead_server as LS  # noqa: E402

s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
srv = uvicorn.Server(uvicorn.Config(LS.build_app(), host="127.0.0.1", port=port, log_level="warning"))
threading.Thread(target=srv.run, daemon=True).start()
for _ in range(50):
    try:
        httpx.get(f"http://127.0.0.1:{port}/runs/0")
        break
    except httpx.HTTPError:
        time.sleep(0.1)
os.environ["LEAD_URL"] = f"http://127.0.0.1:{port}"

from fastapi.testclient import TestClient  # noqa: E402

import console_api  # noqa: E402
import order_api  # noqa: E402

api = TestClient(order_api.app, raise_server_exceptions=False)
PUB = {"X-Afterbell-Public": "1"}

# 0) 컨테이너에서 호스트 찾기: /proc/net/route의 기본 경로 게이트웨이
ROUTE = ("Iface\tDestination\tGateway\tFlags\n"
         "eth0\t00000000\t010014AC\t0003\n"
         "eth0\t000014AC\t00000000\t0001\n")
assert console_api._gateway(ROUTE) == "172.20.0.1" and console_api._gateway("Iface\n") is None

# 1) 처음엔 보고 없음. 공개 주소는 보기·묻기 모두 403
assert api.get("/console/api/incidents/173/lead").json()["state"] == "none"
assert api.get("/console/api/incidents/173/lead", headers=PUB).status_code == 403
assert api.post("/console/api/incidents/173/lead", json={}, headers=PUB).status_code == 403
assert api.post("/console/api/incidents/abc/lead", json={}).status_code == 400

# 2) 묻기 → 실행 중 → 다른 장애는 409(한 번에 하나) → 끝나면 보고와 맡긴 일
r = api.post("/console/api/incidents/173/lead", json={})
assert r.status_code == 200 and r.json()["state"] == "running", r.text
assert "장애 173를 정리해줘" in r.json()["question"]
busy = api.post("/console/api/incidents/177/lead", json={})
assert busy.status_code == 409 and "다른 질문을 처리 중" in busy.json()["detail"], busy.text
assert "elapsed" in api.get("/console/api/incidents/173/lead").json()
for _ in range(60):
    d = api.get("/console/api/incidents/173/lead").json()
    if d["state"] != "running":
        break
    time.sleep(0.1)
assert d["state"] == "done", d
assert d["report"].startswith("## 장애 요약") and "Warning" not in d["report"] and "장애 173를 정리해줘" in d["report"]
assert d["trace"].startswith("---- 총괄 Agent가 맡긴 일") and "1. → Reward Agent" in d["trace"] and d["sec"] >= 1

# 3) 질문을 바꿀 수 있고, 장애 번호가 없으면 앞에 붙인다
r = api.post("/console/api/incidents/177/lead", json={"question": "배포 때문인지만 알려줘"}).json()
assert r["question"] == "(장애 177) 배포 때문인지만 알려줘", r
for _ in range(60):
    if api.get("/console/api/incidents/177/lead").json()["state"] != "running":
        break
    time.sleep(0.1)

# 4) 기록 파일에서 다시 읽는다(서버 재시작)
LS.load()
assert set(LS.RUNS) == {"173", "177"} and LS.RUNS["173"]["state"] == "done"

# 5) 총괄이 실패하면 이유를 남긴다
fake.write_text('#!/usr/bin/env bash\necho "로그인 필요"; exit 1\n', encoding="utf-8")
api.post("/console/api/incidents/174/lead", json={})
for _ in range(60):
    d = api.get("/console/api/incidents/174/lead").json()
    if d["state"] != "running":
        break
    time.sleep(0.1)
assert d["state"] == "error" and "종료 코드 1" in d["error"] and "로그인 필요" in d["error"], d

# 6) 총괄 실행 서버가 꺼져 있으면 503과 안내
os.environ["LEAD_URL"] = "http://127.0.0.1:1"
r = api.get("/console/api/incidents/173/lead")
assert r.status_code == 503 and "start.sh" in r.json()["detail"], r.text

# 7) 화면: 운영 화면만 카드, 공개는 없음(readonly면 만들지 않음)
html = (HERE / "console.html").read_text(encoding="utf-8")
assert 'if (!readonly) { $("#main").insertAdjacentHTML("beforeend", `<section class="card lead" id="leadcard"' in html
assert "function md(text)" in html and "총괄 보고 받기" in html

srv.should_exit = True
print("모두 통과")
