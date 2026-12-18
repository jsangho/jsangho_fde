"""고객 안내 Agent를 A2A 서버로 띄운다 (총괄 Agent의 하위 에이전트, 2026-12-18).

- Agent Card: http://127.0.0.1:9006/.well-known/agent-card.json  (skill: 고객 안내)
- 장애 번호만 오면(규칙, LLM 없음): 고객에게 보낼 알림 제목·문장(보상 화면과 같은 문구), 받을 고객 수, 발송 상태.
- 고객(C-031 같은 번호나 이름)과 문의가 오면: 보상 화면 API에서 그 고객의 사실(피해 장애, 쿠폰, 지급·발송 상태, 겹친 장애)을
  규칙으로 모으고, Claude Code haiku가 **도구 없이** 그 사실만으로 상담원이 쓸 답변 초안을 쓴다.
- 보내지 않는다. 지급·발송은 보상 화면에서 사람이 한다.

실행: ~/hw_zabbix/a2a/.venv/bin/python ~/hw_zabbix/a2a/cs_server.py
환경변수: CS_PORT(9006), CONSOLE_URL(rule_agents와 같음), CS_ASK_CMD(테스트에서 바꾼다: 인자 1개 = 질문)
"""
import asyncio
import os
import re
from pathlib import Path

import httpx
import uvicorn
from a2a.helpers import new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import AgentSkill

import rule_agents as R

HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("CS_PORT", "9006"))
TIMEOUT = 90
PROMPT = HERE.parent / "agent" / "cs_prompt.md"


def ask_cmd(question: str) -> list[str]:
    """질문은 -p 바로 뒤. 도구는 하나도 주지 않는다(사실은 질문에 다 넣는다)."""
    c = os.environ.get("CS_ASK_CMD")
    if c:
        return [c, question]
    return [str(Path.home() / ".local/bin/claude"), "-p", question, "--model", "haiku", "--tools", "",
            "--strict-mcp-config", "--no-session-persistence", "--max-turns", "1",
            "--append-system-prompt", PROMPT.read_text(encoding="utf-8")]


async def _plan(http: httpx.AsyncClient, eid: str) -> dict | None:
    r = await http.get(f"{R.console_url()}/console/api/incidents/{eid}")
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


async def _recent_ids(http: httpx.AsyncClient) -> list[str]:
    """보상 대상이 있는(복구됨, 기준 충족) 최근 장애 번호."""
    r = await http.get(f"{R.console_url()}/console/api/incidents")
    r.raise_for_status()
    return [i["eventid"] for i in r.json() if i.get("resolved") and i.get("qualifies")]


def _send_state(p: dict) -> str:
    cs = p["customers"]
    paid = [c for c in cs if c["rewarded"]]
    waiting = sum(1 for c in paid if c["status"] == "발송 대기")
    sent = sum(1 for c in paid if c["status"] == "발송됨")
    return (f"발송됨 {sent}명, 발송 대기 {waiting}명(승인 뒤 {p['policy'].get('send_hold_sec', 300) // 60}분 안에는 멈출 수 있음), "
            f"아직 승인 전 {p['remaining']}명, 제외 {p['excluded_count']}명"
            + (f", 겹친 장애에서 이미 받아 안 보냄 {sum(1 for c in cs if c['covered'])}명" if any(c["covered"] for c in cs) else ""))


def notice_text(p: dict) -> str:
    """장애 한 건의 고객 알림(보상 화면의 알림 미리보기와 같은 문구)과 발송 상태."""
    inc = p["incident"]
    head = f"장애 {inc['eventid']} · {p['cause_label']}"
    if p.get("state") == "open":
        return f"{head}: 아직 복구 전이라 알림을 만들지 않아요(복구 뒤 실제 피해 시간과 대상이 정해져요)."
    if not p.get("qualifies"):
        return f"{head}: 보상 기준에 못 미쳐 보상 알림을 보내지 않아요."
    n = p["notice"]
    return "\n".join([f"{head}: 받을 고객 {len(p['customers'])}명, 쿠폰 {p['coupon']:,}원",
                      f"- 알림 제목: {n['title']}",
                      f"- 알림 문장: {n['text']}",
                      f"- 발송 상태: {_send_state(p)}"])


def find_customers(text: str, plans: list[dict]) -> list[str]:
    """질문 속 고객 번호(C-031) 또는 이름(보상 대상 고객 이름과 같은 글자)."""
    ids = set(re.findall(r"\bC-\d{1,5}\b", text))
    for p in plans:
        for c in p.get("customers", []):
            if c["name"] and c["name"] in text:
                ids.add(c["customer_id"])
    return sorted(ids)


def customer_facts(cid: str, plans: list[dict]) -> list[str]:
    """한 고객의 사실(보상 화면 값 그대로)."""
    out = []
    for p in plans:
        row = next((c for c in p.get("customers", []) if c["customer_id"] == cid), None)
        if not row:
            continue
        w = p["window"]
        if row["rewarded"]:
            state = f"{row['status']}({row['rewarded_at']} 승인)"
        elif row["covered"]:
            state = "겹친 장애에서 이미 보상받아 이 장애로는 보내지 않음"
        elif row["excluded"]:
            state = f"지급에서 제외됨(사유: {row['excluded']['reason']})"
        else:
            state = "아직 승인 전(운영팀이 보상 화면에서 승인해야 발송)"
        orders = ", ".join(f"{o['order_id']} {o['store']} {o['menu']} {o['amount']:,}원" for o in row["order_details"])
        out.append(f"- 장애 {p['incident']['eventid']} · {p['cause_label']} (실제 피해 {w['start'][5:16].replace('T', ' ')}"
                   f"~{w['end'][11:16]}): 피해 {', '.join(row['reasons'])}, 주문 {orders or ', '.join(row['orders'])}, "
                   f"쿠폰 {row['amount']:,}원 (유효 {p['policy']['coupon_valid_days']}일), 상태: {state}"
                   + (f", 겹친 장애: {', '.join(o['label'] + ' ' + str(o['coupon']) + '원' for o in row['overlaps'])}"
                      if row["overlaps"] else ""))
        out.append(f"  - 이 장애의 고객 알림 문장: {p['notice']['text']}")
    return out


async def answer(text: str) -> str:
    async with httpx.AsyncClient(timeout=60) as http:
        ids = R.incident_ids(text)
        search = ids or await _recent_ids(http)  # 장애 번호가 없으면 최근 보상 대상 장애에서 고객을 찾는다
        plans, missing = [], []
        for eid in search[:5]:
            p = await _plan(http, eid)
            (plans.append(p) if p else missing.append(eid))
    ready = [p for p in plans if p.get("state") == "resolved" and p.get("qualifies")]
    custs = find_customers(text, ready)
    if not custs:  # 고객이 없으면 장애별 알림만 (규칙)
        if not ids:
            return "장애 번호나 고객(C-031 같은 번호, 이름)을 알려 주세요. 장애 번호를 주면 고객 알림 문구와 발송 상태를 알려 줘요."
        parts = [notice_text(p) for p in plans] + [f"장애 {e}: 없는 장애 번호예요." for e in missing]
        parts.append("(고객 안내 Agent는 문구만 만들어요. 알림은 운영팀이 보상 화면에서 승인해야 나가요.)")
        return "\n".join(parts)
    parts = []
    for cid in custs[:3]:
        facts = customer_facts(cid, ready)
        if not facts:
            parts.append(f"{cid}: 장애 {', '.join(search[:5])}의 보상 대상이 아니에요(피해 기록 없음).")
            continue
        name = next(c["name"] for p in ready for c in p["customers"] if c["customer_id"] == cid)
        fact_text = f"고객 {name}({cid})의 사실:\n" + "\n".join(facts)
        q = f"고객 문의(상담원이 받은 내용): {text}\n\n보상 화면에서 가져온 사실(그대로 믿어도 됨):\n{fact_text}"
        draft = await _draft(q)
        parts.append(f"{fact_text}\n\n상담원 답변 초안:\n{draft}")
    parts.append("(초안이에요. 보내지 않았어요. 상담원이 확인한 뒤 보내요.)")
    return "\n\n".join(parts)


async def _draft(question: str) -> str:
    p = await asyncio.create_subprocess_exec(*ask_cmd(question), stdout=asyncio.subprocess.PIPE,
                                             stderr=asyncio.subprocess.STDOUT, stdin=asyncio.subprocess.DEVNULL)
    try:
        out, _ = await asyncio.wait_for(p.communicate(), TIMEOUT)
    except asyncio.TimeoutError:
        p.kill()
        return f"(초안 작성이 {TIMEOUT}초를 넘어 멈췄어요. 위 사실로 직접 답해 주세요.)"
    text = out.decode("utf-8", "replace").strip()
    if p.returncode or not text:
        return f"(초안 작성 실패, 종료 코드 {p.returncode}: {text[-200:]}. 위 사실로 직접 답해 주세요.)"
    return text


class CsExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        try:
            text = await answer(context.get_user_input())
        except (httpx.HTTPError, KeyError, ValueError, OSError) as e:
            text = f"보상 화면 API를 읽지 못했어요({R.console_url()}): {e!r}"
        await event_queue.enqueue_event(new_text_message(text, context_id=context.context_id))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("cancel 미지원")


def cs_card(port: int = PORT):
    return R._card("Customer Notice Agent", "배달앱 고객 안내 Agent · 장애 보상 알림 문구와 발송 상태, 고객 문의에 대한 상담원 답변 초안 "
                   "(보내지 않음)", port,
                   AgentSkill(id="customer_notice", name="고객 안내",
                              description="장애 번호를 주면 고객 알림 제목·문장, 받을 고객 수, 발송 상태를 준다(규칙). "
                                          "고객 번호(C-031)나 이름과 문의를 주면 그 고객의 보상 사실과 상담원 답변 초안을 준다.",
                              tags=["고객", "안내", "상담"],
                              examples=["장애 174 고객 알림 문구", "C-031 고객이 쿠폰이 안 왔다고 문의했어. 답변 초안 써줘"]))


def build_app(port: int = PORT):
    return R.build_app(cs_card(port), CsExecutor())


if __name__ == "__main__":
    uvicorn.run(build_app(), host="127.0.0.1", port=PORT, log_level="warning")
