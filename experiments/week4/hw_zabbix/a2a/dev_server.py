"""개발 Agent를 A2A 서버로 띄운다 (설계서 고민 1: 장애 시 개발 Agent ↔ Zabbix Agent 협업).

- Agent Card: http://127.0.0.1:9005/.well-known/agent-card.json  (skill: 코드 원인 분석)
- 할 일: 장애가 배포(코드 변경) 때문인지, 코드의 어디가 피해와 관련 있는지, 개발자가 고칠 것을 제안한다.
- 순서
  1. 규칙으로 사실을 모은다: 장애 번호 → 보상 화면 API로 실제 피해 시간과 사유, 배포 기록(deploys.jsonl)에서
     그 시간 앞뒤 배포, 지금 이미지(hwzbx-app:latest)와 직전 이미지(:prev)의 코드 차이.
  2. Claude Code haiku가 그 사실과 두 이미지의 코드를 **읽기 도구만으로**(Read, Grep, Glob) 보고 답한다.
- 코드를 고치거나 배포하지 않는다. 장애 조사(Zabbix·주문 기록)는 장애 조사 Agent가 한다.

실행: ~/hw_zabbix/a2a/.venv/bin/python ~/hw_zabbix/a2a/dev_server.py
환경변수: DEV_PORT(9005), CONSOLE_URL(rule_agents와 같음), DEV_WORK(코드 사본 폴더, 기본 ~/hw_zabbix/a2a/dev_work),
         DEV_ASK_CMD(테스트에서 바꾼다: 인자 1개 = 질문, 작업 폴더 = 코드 사본)
"""
import asyncio
import difflib
import json
import os
import re
import shutil
import subprocess
import io
import tarfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import uvicorn
from a2a.helpers import new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import AgentSkill

import rule_agents as R

HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("DEV_PORT", "9005"))
TIMEOUT = 150
IMAGE = "hwzbx-app"
DEPLOY_LOOKBACK = timedelta(hours=6)  # 장애 시작 전 이 시간 안의 배포를 본다
PROMPT = (HERE.parent / "agent" / "dev_prompt.md")


def work_dir() -> Path:
    return Path(os.environ.get("DEV_WORK", HERE / "dev_work"))


def ask_cmd(question: str) -> list[str]:
    """질문은 -p 바로 뒤에 둔다(--allowedTools는 값을 여러 개 받아 뒤의 글을 도구 이름으로 먹는다)."""
    c = os.environ.get("DEV_ASK_CMD")
    if c:
        return [c, question]
    return [str(Path.home() / ".local/bin/claude"), "-p", question, "--model", "haiku",
            "--tools", "Read,Grep,Glob", "--allowedTools", "Read,Grep,Glob",
            "--strict-mcp-config", "--no-session-persistence", "--max-turns", "12",
            "--append-system-prompt", PROMPT.read_text(encoding="utf-8")]


# ---- 1. 사실 모으기 (규칙) ----

def read_deploys() -> list[dict]:
    """배포 기록. 컨테이너 기록 폴더의 deploys.jsonl (deploy_guard.py가 남긴다)."""
    out = subprocess.run(["docker", "exec", "hwzbx-order-api", "cat", "/data/deploys.jsonl"],
                         capture_output=True, text=True, timeout=20)
    return [json.loads(x) for x in out.stdout.splitlines() if x.strip()]


def deploy_runs(rows: list[dict]) -> list[dict]:
    """기록 줄을 배포 한 번씩으로 묶는다: 배포 전 확인에서 멈춤, 또는 배포(유지보수 시작) + 배포 뒤 감시 판정."""
    runs, cur = [], None
    for r in rows:
        if r["step"] == "precheck" and not r.get("ok"):
            runs.append({"ts": r["ts"], "result": "배포 전 확인에서 멈춤(배포 안 함)", "reasons": r.get("reasons", [])})
        elif r["step"] == "maint-start":
            cur = {"ts": r["ts"], "result": "배포함, 감시 판정 없음(중간에 끊김)", "reasons": []}
            runs.append(cur)
        elif r["step"] == "watch" and cur is not None:
            cur["result"] = "배포함, 감시 정상" if r.get("ok") else "배포함, 감시에서 되돌리기 권고"
            cur["reasons"] = r.get("reasons", [])
            cur["watch_until"] = r.get("until")
            cur = None
    return runs


def deploys_near(runs: list[dict], start: datetime, end: datetime) -> dict:
    """장애 시간대와 배포의 관계: 장애 전 DEPLOY_LOOKBACK 안의 배포, 장애 중 배포, 장애 전 마지막 배포."""
    before = [r for r in runs if start - DEPLOY_LOOKBACK <= datetime.fromisoformat(r["ts"]) < start
              and r["result"].startswith("배포함")]
    during = [r for r in runs if start <= datetime.fromisoformat(r["ts"]) <= end]
    last = [r for r in runs if datetime.fromisoformat(r["ts"]) < start and r["result"].startswith("배포함")]
    return {"before": before, "during": during, "last_before": last[-1] if last else None}


def image_id(tag: str) -> str | None:
    r = subprocess.run(["docker", "image", "inspect", "-f", "{{.Id}} {{.Created}}", f"{IMAGE}:{tag}"],
                       capture_output=True, text=True, timeout=20)
    return r.stdout.strip() or None


def export_code(tag: str, dest: Path) -> None:
    """이미지의 /app 코드(.py, .json, .html)를 dest에 푼다. 컨테이너를 잠깐 만들었다 지운다(실행하지 않음)."""
    cid = subprocess.run(["docker", "create", f"{IMAGE}:{tag}"], capture_output=True, text=True,
                         timeout=30, check=True).stdout.strip()
    try:
        tar = subprocess.run(["docker", "cp", f"{cid}:/app/.", "-"], capture_output=True, timeout=60, check=True).stdout
    finally:
        subprocess.run(["docker", "rm", cid], capture_output=True, timeout=30)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        for m in t.getmembers():
            name = Path(m.name).name
            if m.isfile() and name.endswith((".py", ".json", ".html")) and "/" not in m.name.strip("./"):
                f = t.extractfile(m)
                (dest / name).write_bytes(f.read())


def snapshot() -> dict:
    """지금 이미지와 직전 이미지의 코드 사본과 차이를 작업 폴더에 만든다. 이미지가 같으면 다시 만들지 않는다."""
    w = work_dir()
    w.mkdir(parents=True, exist_ok=True)
    info = {}
    for tag in ("latest", "prev"):
        iid = image_id(tag)
        info[tag] = iid
        mark = w / f"{tag}.id"
        if iid and (not mark.exists() or mark.read_text() != iid):
            export_code(tag, w / tag)
            mark.write_text(iid)
    info["diff"] = write_diff(w)
    return info


def write_diff(w: Path) -> dict:
    """prev → latest 차이를 diff.txt로 쓰고 바뀐 파일 목록을 돌려준다."""
    a, b = w / "prev", w / "latest"
    if not a.exists() or not b.exists():
        (w / "diff.txt").write_text("직전 이미지가 없어 비교할 수 없음\n", encoding="utf-8")
        return {"changed": [], "added": [], "removed": [], "note": "직전 이미지 없음"}
    names = sorted({p.name for p in a.iterdir()} | {p.name for p in b.iterdir()})
    out, changed, added, removed = [], [], [], []
    for n in names:
        fa, fb = a / n, b / n
        if not fa.exists():
            added.append(n)
            continue
        if not fb.exists():
            removed.append(n)
            continue
        la = fa.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        lb = fb.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        d = list(difflib.unified_diff(la, lb, f"prev/{n}", f"latest/{n}"))
        if d:
            changed.append(f"{n} (+{sum(1 for x in d if x.startswith('+') and not x.startswith('+++'))}"
                           f" -{sum(1 for x in d if x.startswith('-') and not x.startswith('---'))})")
            out += d
    (w / "diff.txt").write_text("".join(out) or "차이 없음\n", encoding="utf-8")
    return {"changed": changed, "added": added, "removed": removed}


KST = timezone(timedelta(hours=9))


def image_built(info: str | None) -> datetime | None:
    """image_id()가 준 'sha256:... 빌드시각'에서 빌드 시각(한국 시간)."""
    if not info or " " not in info:
        return None
    ts = info.split(" ", 1)[1].strip()
    ts = re.sub(r"(\.\d{6})\d+", r"\1", ts).replace("Z", "+00:00")  # 나노초 → 마이크로초
    try:
        return datetime.fromisoformat(ts).astimezone(KST)
    except ValueError:
        return None


def code_at(start: datetime, built: dict) -> str:
    """장애가 시작될 때 돌던 코드가 남은 이미지(prev, latest)에 있는지. 빌드 시각으로 판단한다."""
    p, l = built.get("prev"), built.get("latest")
    if p and p <= start and (not l or l > start):
        return "prev/ (직전 이미지가 장애 전에 빌드됐고 지금 이미지는 장애 뒤 빌드)"
    if l and l <= start:
        return "latest/ (지금 이미지가 장애 전에 빌드됨)"
    return ("남아 있지 않음: 두 이미지 모두 장애 뒤에 빌드됐다. 장애 당시 코드는 볼 수 없고, "
            "지금 코드로 '같은 고장이 다시 나면 어떻게 되는지'만 말할 수 있다")


def _fmt_run(r: dict) -> str:
    why = f" ({'; '.join(r['reasons'])})" if r.get("reasons") else ""
    return f"{r['ts']} {r['result']}{why}"


async def gather_facts(text: str, http: httpx.AsyncClient) -> str:
    """질문에 붙일 사실(규칙으로 모은 것)을 글로."""
    lines = []
    runs = deploy_runs(await asyncio.to_thread(read_deploys))
    snap = await asyncio.to_thread(snapshot)
    built = {t: image_built(snap[t]) for t in ("latest", "prev")}
    ids = R.incident_ids(text)
    for eid in ids[:3]:
        r = await http.get(f"{R.console_url()}/console/api/incidents/{eid}")
        if r.status_code != 200:
            lines.append(f"- 장애 {eid}: 보상 화면 API에서 찾지 못함")
            continue
        p = r.json()
        w = p.get("window")
        if not w:
            lines.append(f"- 장애 {eid} · {p['cause_label']}: 아직 복구 전이라 실제 피해 시간 없음")
            continue
        st, en = datetime.fromisoformat(w["start"]), datetime.fromisoformat(w["end"])
        near = deploys_near(runs, st, en)
        lines.append(f"- 장애 {eid} · {p['cause_label']} (사유 키 {p['cause']}): 실제 피해 {w['start']} ~ {w['end']}")
        lines.append(f"  - 장애 전 {int(DEPLOY_LOOKBACK.total_seconds() // 3600)}시간 안의 배포: "
                     + ("; ".join(_fmt_run(x) for x in near["before"]) or "없음"))
        lines.append("  - 장애 중 배포 시도: " + ("; ".join(_fmt_run(x) for x in near["during"]) or "없음"))
        lines.append("  - 장애 전 마지막 배포: " + (_fmt_run(near["last_before"]) if near["last_before"] else "기록 없음"))
        lines.append("  - 장애 당시 코드: " + code_at(st, built))
    if not ids:
        lines.append("- 장애 번호가 없음. 최근 배포만 적는다.")
    lines.append("- 최근 배포 5번: " + ("; ".join(_fmt_run(x) for x in runs[-5:]) or "기록 없음"))
    d = snap["diff"]
    kst = {t: built[t].strftime("%m-%d %H:%M") if built[t] else "없음" for t in built}
    lines.append(f"- 코드 사본: latest/ = 지금 이미지(빌드 {kst['latest']}), prev/ = 직전 이미지(빌드 {kst['prev']}), "
                 "한국 시간. 차이는 diff.txt")
    lines.append(f"- prev → latest 바뀐 파일: {', '.join(d['changed']) or '없음'}"
                 + (f"; 새 파일 {', '.join(d['added'])}" if d["added"] else "")
                 + (f"; 지운 파일 {', '.join(d['removed'])}" if d["removed"] else ""))
    return "\n".join(lines)


# ---- 2. haiku가 코드를 읽고 답한다 ----

async def analyze(text: str) -> str:
    async with httpx.AsyncClient(timeout=30) as http:
        facts = await gather_facts(text, http)
    w = work_dir()
    (w / "facts.md").write_text(facts + "\n", encoding="utf-8")
    question = f"요청: {text}\n\n규칙으로 모은 사실(그대로 믿어도 됨):\n{facts}"
    p = await asyncio.create_subprocess_exec(*ask_cmd(question), cwd=str(w), stdout=asyncio.subprocess.PIPE,
                                             stderr=asyncio.subprocess.STDOUT, stdin=asyncio.subprocess.DEVNULL)
    try:
        out, _ = await asyncio.wait_for(p.communicate(), TIMEOUT)
    except asyncio.TimeoutError:
        p.kill()
        return f"코드 분석 시간이 {TIMEOUT}초를 넘어 멈췄어요.\n규칙으로 모은 사실:\n{facts}"
    answer = out.decode("utf-8", "replace").strip()
    if p.returncode or not answer:
        return f"코드 분석 실패(종료 코드 {p.returncode}): {answer[-300:]}\n규칙으로 모은 사실:\n{facts}"
    return answer


class DevExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        try:
            answer = await analyze(context.get_user_input())
        except (httpx.HTTPError, subprocess.SubprocessError, OSError, ValueError, KeyError) as e:
            answer = f"개발 Agent가 사실을 모으지 못했어요: {e!r}"
        await event_queue.enqueue_event(new_text_message(answer, context_id=context.context_id))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("cancel 미지원")


def dev_card(port: int = PORT):
    return R._card("Dev Agent", "배달앱 개발 Agent · 장애가 배포(코드 변경) 때문인지 보고, 관련 코드 위치와 고칠 것을 제안 "
                   "(코드를 읽기만 함, 고치거나 배포하지 않음)", port,
                   AgentSkill(id="code_cause", name="코드 원인 분석",
                              description="장애 번호를 주면 그 시간 앞뒤 배포 기록, 직전 이미지와의 코드 차이, 피해와 관련된 코드 위치를 "
                                          "보고 배포 관련 여부와 개발 조치(코드 수정 제안)를 알려 준다.",
                              tags=["개발", "코드", "배포"],
                              examples=["장애 174가 배포 때문이야? 코드에서 고칠 곳은?"]))


def build_app(port: int = PORT):
    return R.build_app(dev_card(port), DevExecutor())


if __name__ == "__main__":
    uvicorn.run(build_app(), host="127.0.0.1", port=PORT, log_level="warning")
