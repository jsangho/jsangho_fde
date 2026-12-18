"""가게·라이더 연락 Agent를 A2A 서버로 띄운다 (총괄 Agent의 하위 에이전트, 규칙, LLM 없음, 2026-12-18).

- Agent Card: http://127.0.0.1:9007/.well-known/agent-card.json  (skill: 가게·라이더 연락)
- 장애 번호를 받으면 영향 받은 가게·라이더 목록(주문 수, 금액, 지연 시간)과 보낼 연락 문구를 준다.
  - 가게 접수 오류: 주문이 가게에 전달되지 못하고 자동 취소된 가게 → 단말 연결 확인 요청, 고객 환불·보상은 본사가.
  - 배차 지연: 조리가 끝났는데 라이더 배정이 늦은 가게(픽업 지연)와, 그 주문을 맡은 라이더 → 장애 사실과 우선 픽업 안내.
  - 결제 오류: 결제 단계에서 취소돼 가게·라이더에게 주문이 가지 않았다 → 연락 필요 없음(참고로 가게별 놓친 주문 수).
- 연락하지 않는다. 연락은 운영팀이 한다. 문구에 보상·평가 같은 약속은 넣지 않는다.

실행: ~/hw_zabbix/a2a/.venv/bin/python ~/hw_zabbix/a2a/partner_server.py
환경변수: PARTNER_PORT(9007), PARTIES_CMD(테스트에서 바꾼다: 인자 = 장애 번호들, 출력 = parties_query.py와 같은 JSON)
"""
import asyncio
import json
import os
import shlex
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import uvicorn
from a2a.helpers import new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import AgentSkill

import rule_agents as R

HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("PARTNER_PORT", "9007"))
TOP = 10  # 목록은 영향이 큰 순서로 10곳(명)까지


async def query(ids: list[str]) -> list[dict]:
    """컨테이너 안에서 parties_query.py를 돌려 피해 주문의 가게·라이더·시각을 받는다(읽기만)."""
    c = os.environ.get("PARTIES_CMD")
    if c:
        cmd, stdin = shlex.split(c) + ids, None
    else:
        cmd = ["docker", "exec", "-i", "hwzbx-order-api", "python", "-", *ids]
        stdin = (HERE / "parties_query.py").read_bytes()
    p = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                             stderr=asyncio.subprocess.PIPE)
    out, err = await asyncio.wait_for(p.communicate(stdin), 90)
    if p.returncode:
        raise RuntimeError(f"조회 실패(종료 코드 {p.returncode}): {err.decode('utf-8', 'replace')[-300:]}")
    return json.loads(out)


def _hm(ts: str | None) -> str:
    return ts[11:16] if ts else "?"


def _min(a: str | None, b: str | None) -> float | None:
    if not a or not b:
        return None
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60


def _by(rows: list[dict], key: str) -> list[tuple[str, list[dict]]]:
    g = defaultdict(list)
    for r in rows:
        g[r.get(key) or "?"].append(r)
    return sorted(g.items(), key=lambda kv: (-len(kv[1]), kv[0]))


def describe(d: dict) -> str:
    head = f"장애 {d['eventid']} · {d.get('cause_label', '?')}"
    if d.get("error"):
        return f"장애 {d['eventid']}: {d['error']}"
    if d.get("state") != "resolved":
        return f"{head}: 아직 복구 전이라 영향 받은 가게·라이더를 정하지 않아요(복구 뒤 실제 피해 시간으로 계산)."
    w, rows, cause = d["window"], d["orders"], d["cause"]
    when = f"{w['start'][5:10]} {_hm(w['start'])}~{_hm(w['end'])}"
    if not rows:
        return f"{head}: 피해 주문이 없어 연락할 곳이 없어요."
    lines = [f"{head} ({when}), 피해 주문 {len(rows)}건"]
    if cause == "payment":
        lines.append("- 연락 필요 없음: 결제 단계에서 취소돼 가게와 라이더에게 주문이 가지 않았어요.")
        lines.append("- 참고(가게별 들어오지 못한 주문): " + ", ".join(
            f"{g[0]['store']} {len(g)}건" for _, g in _by(rows, "store_id")))
        return "\n".join(lines)
    if cause == "store":
        lines.append(f"- 연락할 가게 {len(_by(rows, 'store_id'))}곳 (주문이 가게에 전달되지 못하고 자동 취소):")
        for sid, g in _by(rows, "store_id")[:TOP]:
            amt = sum(r["amount"] or 0 for r in g)
            lines.append(f"  - {g[0]['store']}({sid}): 취소 {len(g)}건, 주문 금액 {amt:,}원, "
                         f"{_hm(min(r['created_at'] for r in g))}~{_hm(max(r['created_at'] for r in g))} 주문")
        lines.append(f"- 가게 연락 문구: \"사장님, {when}에 주문 단말 연동이 끊겨 주문 [건수]건이 가게에 전달되지 못하고 "
                     "자동 취소됐습니다. 고객 결제는 환불됐고 고객 안내와 보상은 본사에서 합니다. 지금 단말에 새 주문이 "
                     "정상으로 들어오는지 한 번 확인 부탁드립니다.\"")
        lines.append("- 라이더: 연락 필요 없음(취소된 주문이라 배차 전).")
        return "\n".join(lines)
    if cause == "dispatch":
        waits = [m for r in rows if (m := _min(r.get("dispatch_fail_at"), r.get("picked_at"))) is not None]
        lines.append(f"- 배차 실패부터 픽업까지: 평균 {sum(waits) / len(waits):.0f}분, 최대 {max(waits):.0f}분"
                     if waits else "- 배차 실패부터 픽업까지: 기록 없음")
        stuck = [r for r in rows if not r.get("picked_at") and r.get("status") not in ("취소", "배달 완료")]
        if stuck:
            lines.append(f"- 아직 픽업 안 된 주문 {len(stuck)}건: " + ", ".join(r["order_id"] for r in stuck[:10]))
        lines.append(f"- 연락할 가게 {len(_by(rows, 'store_id'))}곳 (조리가 끝났는데 라이더 배정이 늦어 음식이 기다림):")
        for sid, g in _by(rows, "store_id")[:TOP]:
            lines.append(f"  - {g[0]['store']}({sid}): 지연 {len(g)}건")
        riders = _by(rows, "rider_id")
        lines.append(f"- 연락할 라이더 {len(riders)}명 (그 주문을 맡은 라이더, 많은 순 {min(TOP, len(riders))}명): "
                     + ", ".join(f"{rid} {len(g)}건" for rid, g in riders[:TOP]))
        lines.append(f"- 가게 연락 문구: \"사장님, {when}에 라이더 배차 서버 장애로 조리가 끝난 주문 [건수]건의 픽업이 "
                     "늦어졌습니다. 지금은 복구됐습니다. 고객 안내와 보상은 본사에서 합니다. 음식이 오래 기다린 주문이 "
                     "있으면 알려 주세요.\"")
        lines.append(f"- 라이더 연락 문구: \"라이더님, {when}에 배차 서버 장애로 배정이 늦어진 주문 [건수]건이 있었습니다. "
                     "지금은 복구됐습니다. 이 시간의 배달 지연은 배차 서버 장애로 기록돼 있습니다.\"")
        return "\n".join(lines)
    return f"{head}: 이 사유는 연락 규칙이 없어요. 피해 주문 {len(rows)}건."


async def answer(text: str) -> str:
    ids = R.incident_ids(text)
    if not ids:
        return "장애 번호를 알려 주세요(예: 장애 173, 177). 번호가 없으면 보상 Agent의 최근 장애 목록에서 찾을 수 있어요."
    data = await query(ids[:5])
    return "\n".join([describe(d) for d in data]
                     + ["(가게·라이더 연락 Agent는 목록과 문구만 만들어요. 연락은 운영팀이 해요. [건수]는 가게·라이더마다 위 숫자로 채워요.)"])


class PartnerExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        try:
            text = await answer(context.get_user_input())
        except (RuntimeError, OSError, ValueError, KeyError, asyncio.TimeoutError) as e:
            text = f"영향 받은 가게·라이더를 조회하지 못했어요: {e!r}"
        await event_queue.enqueue_event(new_text_message(text, context_id=context.context_id))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("cancel 미지원")


def partner_card(port: int = PORT):
    return R._card("Partner Contact Agent", "배달앱 가게·라이더 연락 Agent · 장애로 영향 받은 가게·라이더 목록과 연락 문구 "
                   "(규칙, 연락하지 않음)", port,
                   AgentSkill(id="partner_contact", name="가게·라이더 연락",
                              description="장애 번호를 주면 영향 받은 가게(주문 수, 금액)와 라이더(맡은 지연 주문), 배차 지연 시간, "
                                          "가게·라이더에게 보낼 연락 문구를 준다. 결제 오류는 연락이 필요 없다고 답한다.",
                              tags=["가게", "라이더", "연락"], examples=["장애 177 연락할 가게 알려줘"]))


def build_app(port: int = PORT):
    return R.build_app(partner_card(port), PartnerExecutor())


if __name__ == "__main__":
    uvicorn.run(build_app(), host="127.0.0.1", port=PORT, log_level="warning")
