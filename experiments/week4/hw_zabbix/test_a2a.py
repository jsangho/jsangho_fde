"""A2A 연결 테스트 (LLM 없음). 실행: python test_a2a.py

장애 조사 Agent(A2A 서버)를 로컬 포트에 띄우고, ask.sh 대신 받은 질문을 되돌려 주는 가짜 명령을 쓴다.
배포 Agent(A2A 클라이언트)가 Agent Card를 읽고 SendMessage로 조사를 맡겨 답을 받는지 본다.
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
tmp = Path(tempfile.mkdtemp(prefix="hw_a2a_"))
fake = tmp / "ask.sh"
fake.write_text('#!/usr/bin/env bash\necho "가짜 조사 결과: $1"\n', encoding="utf-8")
fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
os.environ["ASK_CMD"] = str(fake)

import deploy_agent  # noqa: E402
import investigator_server as inv  # noqa: E402

s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
server = uvicorn.Server(uvicorn.Config(inv.build_app(port), host="127.0.0.1", port=port, log_level="warning"))
threading.Thread(target=server.run, daemon=True).start()
url = f"http://127.0.0.1:{port}"
for _ in range(50):
    try:
        if httpx.get(url + "/.well-known/agent-card.json").status_code == 200:
            break
    except httpx.HTTPError:
        time.sleep(0.1)

# 1) Agent Card
card = httpx.get(url + "/.well-known/agent-card.json").json()
assert card["name"] == "Incident Investigator Agent" and card["skills"][0]["name"] == "장애 조사", card
assert card["supportedInterfaces"][0]["url"] == f"http://127.0.0.1:{port}/"

# 2) 판정 → 질문 문장
v = {"ts": "2026-12-15T11:41:00+09:00", "step": "watch", "ok": False, "since": "2026-12-15T11:38:00+09:00",
     "reasons": ["결제 오류 실패율 36%"]}
q = deploy_agent.question(v)
assert "2026-12-15T11:38:00+09:00 ~ 2026-12-15T11:41:00+09:00" in q and "되돌리기" in q and "결제 오류 실패율 36%" in q
v2 = dict(v, until="2026-12-15T11:38:33+09:00")
assert "11:38:00+09:00 ~ 2026-12-15T11:38:33+09:00" in deploy_agent.question(v2)
assert "피해 주문 금액" in q and "보상액" in q and "직접 더하거나" in q
assert "멈췄어" in deploy_agent.question({"step": "precheck", "reasons": ["열린 장애: x"]})

# 3) A2A로 조사 맡기기 → 가짜 ask.sh가 받은 질문이 그대로 돌아온다
who, report = asyncio.run(deploy_agent.investigate(v, url))
assert who == "Incident Investigator Agent · skill=장애 조사", who
assert report.startswith("가짜 조사 결과: 나는 배포 Agent야") and "36%" in report, report

# 4) 조사 명령이 실패하면 이유를 담아 돌려준다
fake.write_text('#!/usr/bin/env bash\necho "로그인 필요" ; exit 1\n', encoding="utf-8")
_, report = asyncio.run(deploy_agent.investigate(v, url))
assert report.startswith("조사 실패(종료 코드 1)") and "로그인 필요" in report, report

# 5) CLI: 조사 Agent가 꺼져 있으면 종료 코드 3 (배포 판정은 바꾸지 않음)
deploy_agent.URL = "http://127.0.0.1:1"
assert deploy_agent.main(["x", json.dumps(v)]) == 3
assert deploy_agent.main(["x"]) == 64
server.should_exit = True
print("모두 통과")
