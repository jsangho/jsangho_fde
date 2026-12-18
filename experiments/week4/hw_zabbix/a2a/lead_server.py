"""총괄 Agent 실행 서버 (보상 화면의 '총괄 보고 받기' 버튼용, 호스트에서 돈다, 2026-12-18).

보상 화면 서버(컨테이너)는 Claude 로그인과 A2A 에이전트가 있는 호스트에 직접 닿지 않는다. 그래서 호스트에서
이 작은 서버를 도커 네트워크 게이트웨이 주소(예: 172.20.0.1)에만 열고, 컨테이너의 console_api가 이 서버에 맡긴다.
바깥 주소에는 열지 않는다.

- POST /runs {"eventid", "question"} → agent/ask_lead.sh를 백그라운드로 돌린다. 한 번에 하나만(LLM, 메모리). 202 / 409.
- GET  /runs/{eventid} → 그 장애의 마지막 실행: state(none, running, done, error), report, trace, sec, question.
- 실행 결과는 lead_runs.jsonl에 남기고, 다시 띄우면 장애마다 마지막 결과를 읽어 온다.

실행: LEAD_HOST=172.20.0.1 ~/hw_zabbix/a2a/.venv/bin/python ~/hw_zabbix/a2a/lead_server.py   (start.sh가 주소를 찾아 띄움)
환경변수: LEAD_HOST, LEAD_PORT(9010), LEAD_CMD(테스트에서 바꾼다: 인자 1개 = 질문), LEAD_RUNS(기록 파일)
"""
import asyncio
import json
import os
import re
import time
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

HERE = Path(__file__).resolve().parent
TIMEOUT = 420  # 총괄은 보통 1~2분(하위 에이전트 7번)
SPLIT = "---- 총괄 Agent가 맡긴 일"
RUNS: dict[str, dict] = {}
_tasks: set = set()  # 실행 중 작업이 사라지지 않게 잡아 둔다
_busy = {"eventid": None, "started": 0.0}


def runs_file() -> Path:
    return Path(os.environ.get("LEAD_RUNS", HERE / "lead_runs.jsonl"))


def lead_cmd() -> str:
    return os.environ.get("LEAD_CMD", str(HERE.parent / "agent" / "ask_lead.sh"))


def load() -> None:
    RUNS.clear()
    f = runs_file()
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                RUNS[r["eventid"]] = r


def split(out: str) -> tuple[str, str]:
    """ask_lead.sh 출력 → (보고, 맡긴 일 기록)."""
    if SPLIT in out:
        a, b = out.split(SPLIT, 1)
        return a.strip(), (SPLIT + b).strip()
    return out.strip(), ""


async def run(eventid: str, question: str) -> None:
    t0 = time.time()
    rec = {"eventid": eventid, "question": question, "started": t0}
    try:
        p = await asyncio.create_subprocess_exec(lead_cmd(), question, stdin=asyncio.subprocess.DEVNULL,
                                                 stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            out, _ = await asyncio.wait_for(p.communicate(), TIMEOUT)
        except asyncio.TimeoutError:
            p.kill()
            raise RuntimeError(f"{TIMEOUT}초를 넘어 멈췄어요")
        text = re.sub(r"^Warning: no stdin data received.*\n", "", out.decode("utf-8", "replace"), flags=re.M)
        report, trace = split(text)
        if p.returncode or not report:
            rec.update(state="error", error=f"총괄 실행 실패(종료 코드 {p.returncode}): {text[-300:]}")
        else:
            rec.update(state="done", report=report, trace=trace)
    except (OSError, RuntimeError) as e:
        rec.update(state="error", error=str(e))
    rec["sec"] = round(time.time() - t0)
    RUNS[eventid] = rec
    with runs_file().open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    _busy.update(eventid=None, started=0.0)


async def start_run(request: Request):
    body = await request.json()
    eid, q = str(body.get("eventid", "")), str(body.get("question", "")).strip()
    if not re.fullmatch(r"\d{1,9}", eid) or not q or len(q) > 500:
        return JSONResponse({"detail": "장애 번호와 질문(500자 안)이 필요해요"}, status_code=400)
    if _busy["eventid"]:
        ago = int(time.time() - _busy["started"])
        return JSONResponse({"detail": f"총괄 Agent가 다른 질문을 처리 중이에요(장애 {_busy['eventid']}, {ago}초 전 시작). "
                                       "끝난 뒤 다시 눌러 주세요."}, status_code=409)
    _busy.update(eventid=eid, started=time.time())
    RUNS[eid] = {"eventid": eid, "question": q, "started": _busy["started"], "state": "running"}
    t = asyncio.get_running_loop().create_task(run(eid, q))
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return JSONResponse(RUNS[eid], status_code=202)


async def get_run(request: Request):
    eid = request.path_params["eventid"]
    r = RUNS.get(eid)
    if not r:
        return JSONResponse({"eventid": eid, "state": "none"})
    out = dict(r)
    if out["state"] == "running":
        out["elapsed"] = int(time.time() - out["started"])
    return JSONResponse(out)


def build_app() -> Starlette:
    load()
    return Starlette(routes=[Route("/runs", start_run, methods=["POST"]), Route("/runs/{eventid}", get_run)])


if __name__ == "__main__":
    host = os.environ.get("LEAD_HOST", "127.0.0.1")
    uvicorn.run(build_app(), host=host, port=int(os.environ.get("LEAD_PORT", "9010")), log_level="warning")
