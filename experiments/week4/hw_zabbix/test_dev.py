"""개발 Agent 테스트 (LLM·docker 없음). 실행: python test_dev.py

배포 기록, 이미지 코드 꺼내기, 보상 화면 API를 가짜로 바꾸고, Claude 대신 받은 질문과 작업 폴더를 돌려주는
가짜 명령을 쓴다. 규칙으로 모은 사실(배포 관련, 코드 차이)이 맞는지, A2A로 맡길 수 있는지 본다.
"""
import asyncio
import os
import socket
import stat
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "a2a"))
tmp = Path(tempfile.mkdtemp(prefix="hw_dev_"))
fake = tmp / "ask.sh"
fake.write_text('#!/usr/bin/env bash\necho "가짜 분석 (작업 폴더 $(basename $(pwd)), $(ls | tr \'\\n\' \' \'))"\necho "$1"\n',
                encoding="utf-8")
fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
os.environ["DEV_ASK_CMD"] = str(fake)
os.environ["DEV_WORK"] = str(tmp / "work")
os.environ["LEAD_TRACE"] = ""

import dev_server as D  # noqa: E402
import lead_mcp as L  # noqa: E402

DEPLOYS = [
    {"ts": "2026-12-15T11:00:00+09:00", "step": "precheck", "ok": True, "reasons": []},
    {"ts": "2026-12-15T11:00:05+09:00", "step": "maint-start", "maintenanceid": "1"},
    {"ts": "2026-12-15T11:03:05+09:00", "step": "watch", "ok": True, "reasons": []},
    {"ts": "2026-12-15T11:03:06+09:00", "step": "maint-end", "maintenanceid": "1"},
    {"ts": "2026-12-15T12:40:00+09:00", "step": "precheck", "ok": False, "reasons": ["열린 장애: 배차"]},
    {"ts": "2026-12-15T16:20:00+09:00", "step": "maint-start", "maintenanceid": "2"},
    {"ts": "2026-12-15T16:21:00+09:00", "step": "watch", "ok": False, "reasons": ["결제 오류 실패율 36%"]},
]

# 1) 배포 기록 묶기
runs = D.deploy_runs(DEPLOYS)
assert [r["result"] for r in runs] == ["배포함, 감시 정상", "배포 전 확인에서 멈춤(배포 안 함)",
                                       "배포함, 감시에서 되돌리기 권고"], runs
assert runs[2]["reasons"] == ["결제 오류 실패율 36%"]
st, en = datetime.fromisoformat("2026-12-15T12:35:10+09:00"), datetime.fromisoformat("2026-12-15T12:45:00+09:00")
near = D.deploys_near(runs, st, en)
assert [r["ts"] for r in near["before"]] == ["2026-12-15T11:00:05+09:00"]  # 6시간 안
assert [r["result"] for r in near["during"]] == ["배포 전 확인에서 멈춤(배포 안 함)"]
assert near["last_before"]["ts"] == "2026-12-15T11:00:05+09:00"
far = D.deploys_near(runs, datetime.fromisoformat("2026-12-15T23:00:00+09:00"),
                     datetime.fromisoformat("2026-12-15T23:10:00+09:00"))
assert far["before"] == [] and far["last_before"]["ts"] == "2026-12-15T16:20:00+09:00"

# 1-2) 장애 당시 코드: 빌드 시각으로 판단 (docker의 나노초 시각도 읽는다)
b = D.image_built("sha256:x 2026-12-15T16:21:19.229262821+08:00")
assert b.strftime("%m-%d %H:%M") == "12-15 17:21" and D.image_built(None) is None
assert D.code_at(st, {"prev": b, "latest": D.image_built("sha256:y 2026-12-18T08:24:30Z")}).startswith("남아 있지 않음")
assert D.code_at(st, {"prev": D.image_built("sha256:x 2026-12-15T10:00:00+09:00"), "latest": b}).startswith("prev/")
assert D.code_at(st, {"prev": None, "latest": D.image_built("sha256:x 2026-12-15T10:00:00+09:00")}).startswith("latest/")

# 2) 코드 사본과 차이 (이미지가 바뀔 때만 다시 꺼낸다)
CODE = {"prev": {"order_api.py": "def pay():\n    return 1\n", "old.py": "x = 1\n"},
        "latest": {"order_api.py": "def pay():\n    retry()\n    return 1\n", "new.py": "y = 2\n"}}
IDS = {"prev": "sha256:aaa 2026-12-15T10:00:00+09:00", "latest": "sha256:bbb 2026-12-18T09:00:00+09:00"}
exported = []


def fake_export(tag, dest):
    exported.append(tag)
    dest.mkdir(parents=True, exist_ok=True)
    for n, body in CODE[tag].items():
        (dest / n).write_text(body, encoding="utf-8")


D.read_deploys = lambda: DEPLOYS
D.image_id = lambda tag: IDS.get(tag)
D.export_code = fake_export
info = D.snapshot()
assert info["diff"]["changed"] == ["order_api.py (+1 -0)"] and info["diff"]["added"] == ["new.py"]
assert info["diff"]["removed"] == ["old.py"]
assert "+    retry()" in (tmp / "work" / "diff.txt").read_text(encoding="utf-8")
D.snapshot()
assert exported == ["latest", "prev"]  # 같은 이미지는 다시 꺼내지 않는다
IDS["latest"] = "sha256:ccc 2026-12-18T09:30:00+09:00"
D.snapshot()
assert exported == ["latest", "prev", "latest"]
# 직전 이미지가 없으면
IDS.pop("prev")
w2 = tmp / "w2"
os.environ["DEV_WORK"] = str(w2)
assert D.snapshot()["diff"]["note"] == "직전 이미지 없음"
os.environ["DEV_WORK"] = str(tmp / "work")
IDS["prev"] = "sha256:aaa 2026-12-15T10:00:00+09:00"


# 3) 가짜 보상 화면 API + A2A 서버
async def plan(request):
    eid = request.path_params["eid"]
    if eid == "173":
        return JSONResponse({"cause": "dispatch", "cause_label": "배차 지연",
                             "window": {"start": "2026-12-15T12:35:10+09:00", "end": "2026-12-15T12:45:00+09:00"}})
    if eid == "175":
        return JSONResponse({"cause": "payment", "cause_label": "결제 오류"})
    return JSONResponse({"detail": "없음"}, status_code=404)


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


servers = []
cport, dport = free_port(), free_port()
for app, port in ((Starlette(routes=[Route("/console/api/incidents/{eid}", plan)]), cport), (D.build_app(dport), dport)):
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    servers.append(srv)
for port in (cport, dport):
    for _ in range(50):
        try:
            httpx.get(f"http://127.0.0.1:{port}/")
            break
        except httpx.HTTPError:
            time.sleep(0.1)
os.environ["CONSOLE_URL"] = f"http://127.0.0.1:{cport}"
os.environ["AGENT_URLS"] = f"http://127.0.0.1:{dport}"

rows = asyncio.run(L.list_agents_impl())
assert rows[0]["name"] == "Dev Agent" and rows[0]["skills"][0]["name"] == "코드 원인 분석"
a = asyncio.run(L.ask_agent_impl("코드 원인 분석", "장애 173, 175, 999가 배포 때문이야?"))
assert a.startswith("가짜 분석 (작업 폴더 work,"), a
assert "diff.txt" in a and "facts.md" in a and "latest" in a and "prev" in a  # 코드 사본 폴더에서 돈다
assert "장애 173 · 배차 지연 (사유 키 dispatch): 실제 피해 2026-12-15T12:35:10+09:00" in a
assert "장애 전 6시간 안의 배포: 2026-12-15T11:00:05+09:00 배포함, 감시 정상" in a
assert "장애 중 배포 시도: 2026-12-15T12:40:00+09:00 배포 전 확인에서 멈춤(배포 안 함) (열린 장애: 배차)" in a
assert "장애 175 · 결제 오류: 아직 복구 전" in a and "장애 999: 보상 화면 API에서 찾지 못함" in a
assert "장애 당시 코드: prev/ (직전 이미지가 장애 전에 빌드됐고" in a
assert "prev/ = 직전 이미지(빌드 12-15 10:00)" in a
assert "prev → latest 바뀐 파일: order_api.py (+1 -0); 새 파일 new.py; 지운 파일 old.py" in a
# 번호가 없으면 최근 배포만
a = asyncio.run(L.ask_agent_impl("Dev Agent", "최근 배포 괜찮아?"))
assert "장애 번호가 없음" in a and "최근 배포 5번:" in a

# 4) 분석 명령이 실패하면 사실은 그대로 돌려준다
fake.write_text('#!/usr/bin/env bash\necho "로그인 필요"; exit 1\n', encoding="utf-8")
a = asyncio.run(L.ask_agent_impl("Dev Agent", "장애 173"))
assert a.startswith("코드 분석 실패(종료 코드 1)") and "규칙으로 모은 사실" in a and "장애 173 · 배차 지연" in a

# 5) 실제 명령: 질문은 -p 바로 뒤, 도구는 읽기만
os.environ.pop("DEV_ASK_CMD")
cmd = D.ask_cmd("질문")
assert cmd[1:3] == ["-p", "질문"] and cmd[cmd.index("--tools") + 1] == "Read,Grep,Glob"
assert cmd[cmd.index("--allowedTools") + 1] == "Read,Grep,Glob" and "--strict-mcp-config" in cmd
assert "Bash" not in " ".join(cmd[:cmd.index("--append-system-prompt")])

for srv in servers:
    srv.should_exit = True
print("모두 통과")
