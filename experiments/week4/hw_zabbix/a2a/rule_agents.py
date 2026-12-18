"""규칙 에이전트 두 개를 A2A 서버로 띄운다 (LLM 없음, 읽기와 제안만).

- 보상 Agent  http://127.0.0.1:9003  skill "보상안": 장애 번호를 받아 누구에게 얼마, 등급, 승인 방법, 지급 현황을 답한다.
  보상 화면 API(GET /console/api/incidents/{id})를 그대로 읽는다. 화면과 같은 계산(console_api.plan)이다. 지급하지 않는다.
- 배포 Agent  http://127.0.0.1:9004  skill "배포 판단": 지금 배포해도 되는지 배포 전 확인(deploy_guard.precheck)을 돌려 답한다.
  기록(deploys.jsonl)을 남기지 않는 방식으로 부른다(deploy.sh가 그 파일 마지막 줄을 읽기 때문). 배포하지 않는다.

메모리를 아끼려고 두 서버를 한 프로세스에서 띄운다. 바깥에 열지 않는다(127.0.0.1).

실행: ~/hw_zabbix/a2a/.venv/bin/python ~/hw_zabbix/a2a/rule_agents.py
환경변수: CONSOLE_URL(기본 http://127.0.0.1:8090), REWARD_PORT(9003), DEPLOY_PORT(9004),
         DEPLOY_CHECK_CMD(테스트에서 바꾼다. 출력 첫 줄 '통과' 또는 '멈춤', 그 뒤 이유 줄)
"""
import asyncio
import os
import re
import shlex

import httpx
import uvicorn
from a2a.helpers import new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandlerV2
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill
from starlette.applications import Starlette

REWARD_PORT = int(os.environ.get("REWARD_PORT", "9003"))
DEPLOY_PORT = int(os.environ.get("DEPLOY_PORT", "9004"))
# 컨테이너 안 deploy_guard.precheck()를 기록 없이 부른다(precheck 명령은 deploys.jsonl에 남겨서 쓰지 않는다)
DEFAULT_CHECK = ("docker exec hwzbx-order-api python -c "
                 "\"import deploy_guard as G; ok, r = G.precheck(); "
                 "print('통과' if ok else '멈춤'); [print(x) for x in r]\"")
APPROVAL = {"T1": "규칙 승인(T1): 운영자가 보상 화면에서 누르면 바로 승인돼요",
            "T2": "상담원 PIN 승인(T2): 상담원 명단의 상담원이 PIN을 넣어야 해요",
            "T3": "운영 매니저 결정(T3): 화면에서 지급할 수 없고 매니저가 정책부터 정해요"}


def console_url() -> str:
    return os.environ.get("CONSOLE_URL", "http://127.0.0.1:8090")


def check_cmd() -> list[str]:
    return shlex.split(os.environ.get("DEPLOY_CHECK_CMD", DEFAULT_CHECK))


def _hm(ts: str | None) -> str:
    return ts[11:19] if ts and len(ts) >= 19 else "?"


def incident_ids(text: str) -> list[str]:
    """질문에서 장애 번호를 찾는다. '장애 173, 174', '#173', '177번'을 받는다.
    시각(12:35, 12시 35분), 날짜(2026-12-18)와 단위가 붙은 수(3명, 2,000원, 80%)는 장애 번호가 아니다."""
    out = []
    for m in re.finditer(r"(?<![\d:.,/-])\d{1,7}(?![\d:./-]|,\d)", text):  # 날짜(2026-12-18, 12/18)도 아님
        if re.match(r"\s*(시|분|초|명|원|%|건|개|일|월|년|곳|배)", text[m.end():]):
            continue
        if m.group() not in out:
            out.append(m.group())
    return out


def describe_plan(p: dict) -> str:
    """보상 화면 API의 보상안 한 건을 몇 줄로. 숫자는 서버 값을 그대로 쓴다."""
    inc = p["incident"]
    head = f"장애 {inc['eventid']} · {p['cause_label']}"
    if p.get("state") == "open":
        return f"{head}: 아직 복구되지 않아 보상안을 계산하지 않아요(복구된 뒤 실제 피해 시간대로 계산)."
    if not p.get("qualifies"):
        return (f"{head}: 장애 인정 기준(심각도·지속 시간)에 못 미쳐 보상하지 않아요 "
                f"(심각도 {inc['severity']}, {inc.get('duration_sec')}초).")
    w, cs = p["window"], p["customers"]
    paid = sum(1 for c in cs if c["rewarded"])
    covered = sum(1 for c in cs if c["covered"])
    lines = [f"{head}: 실제 피해 시간 {_hm(w['start'])}~{_hm(w['end'])}, 피해 주문 {p['orders']}건",
             f"- 대상: 고객 {len(cs)}명, 고객당 쿠폰 {p['coupon']:,}원, 합계 {p['total']:,}원",
             f"- 등급·승인: {APPROVAL.get(p['tier'], p['tier'])}",
             f"- 지급 현황: 지급 {paid}명, 남음 {p['remaining']}명, 제외 {p['excluded_count']}명"
             + (f", 겹친 장애에서 보상됨 {covered}명" if covered else "")]
    waiting = [a for a in p.get("approvals", []) if a.get("state") == "발송 대기"]
    if waiting:
        lines.append(f"- 발송 대기 중인 승인 {len(waiting)}건(대기 시간 안에는 보상 화면에서 멈출 수 있어요)")
    if p.get("holds"):
        lines.append("- 보류 메모가 있어요(보상 화면에서 확인)")
    if p.get("overlapping"):
        ov = ", ".join(f"장애 {o['eventid']} {o['label']}" for o in p["overlapping"])
        rule = {"per_incident": "장애마다 따로 보상", "max_per_customer": "고객당 가장 큰 쿠폰 하나(차액만)"}.get(
            p.get("overlap_policy"), p.get("overlap_policy"))
        lines.append(f"- 겹친 장애: {ov}. 두 장애에 모두 걸린 고객 {p['overlap_customers']}명, 정책: {rule}")
    if p.get("elsewhere"):
        lines.append(f"- 다른 장애에서 이미 보상한 주문 {len(p['elsewhere'])}건은 뺐어요")
    return "\n".join(lines)


async def reward_answer(text: str, http: httpx.AsyncClient) -> str:
    base = console_url()
    ids = incident_ids(text)
    if not ids:  # 번호가 없으면 최근 장애 목록과 보상 대기 현황
        r = await http.get(f"{base}/console/api/incidents")
        r.raise_for_status()
        rows = r.json()
        if not rows:
            return "최근 장애가 없어요."
        out = ["최근 장애(번호를 주면 자세한 보상안을 알려 줘요):"]
        for i in rows[:10]:
            if not i["resolved"]:
                s = "진행 중"
            elif not i.get("qualifies"):
                s = "보상 기준 미달"
            else:
                s = f"고객 {i['customers']}명 {i['total']:,}원 {i['tier']}, 남음 {i['remaining']}명"
            day = i["start"][5:10] if i.get("start") else "?"
            out.append(f"- 장애 {i['eventid']} · {i['cause_label']} · 시작 {day} {_hm(i['start'])} · {s}")
        return "\n".join(out)
    parts, plans = [], []
    for eid in ids[:5]:
        r = await http.get(f"{base}/console/api/incidents/{eid}")
        if r.status_code == 404:
            parts.append(f"장애 {eid}: 없는 장애 번호예요.")
            continue
        r.raise_for_status()
        p = r.json()
        parts.append(describe_plan(p))
        if p.get("state") == "resolved" and p.get("qualifies"):
            plans.append(p)
    if len(plans) > 1:  # 여러 장애의 합계도 서버 숫자로 계산해 준다(총괄 Agent가 직접 더하지 않게)
        left = sum(c["amount"] for p in plans for c in p["customers"]
                   if not c["rewarded"] and not c["covered"] and not c["excluded"])
        parts.append(f"여러 장애 합계({', '.join('장애 ' + p['incident']['eventid'] for p in plans)}): "
                     f"보상안 {sum(p['total'] for p in plans):,}원, 아직 지급 안 한 금액 {left:,}원, "
                     f"남은 고객 {sum(p['remaining'] for p in plans)}명(장애마다 따로 센 수, 겹친 고객은 두 번 셈)")
    parts.append("(보상 Agent는 보상안만 알려 줘요. 지급은 사람이 보상 화면에서 승인해요.)")
    return "\n".join(parts)


async def deploy_answer(_text: str) -> str:
    # 컨테이너 안 httpx 로그는 stderr로 나오므로 따로 받는다(판정은 stdout만 본다)
    p = await asyncio.create_subprocess_exec(*check_cmd(), stdout=asyncio.subprocess.PIPE,
                                             stderr=asyncio.subprocess.PIPE)
    out, err = await asyncio.wait_for(p.communicate(), 60)
    lines = [x for x in out.decode("utf-8", "replace").strip().splitlines() if x.strip()]
    if p.returncode or not lines or lines[0] not in ("통과", "멈춤"):
        why = " ".join(lines + err.decode("utf-8", "replace").strip().splitlines()[-3:])
        return f"배포 전 확인을 하지 못했어요(종료 코드 {p.returncode}): {why[-300:]}"
    if lines[0] == "통과":
        return ("배포 전 확인: 통과. 열린 장애, 장애 시험, 최근 2분 실패율 모두 문제없어요. 지금 배포해도 돼요.\n"
                "(배포 Agent는 판단만 해요. 배포는 사람이 deploy.sh로 하고, 배포 뒤 감시는 deploy.sh가 해요.)")
    return ("배포 전 확인: 멈춤. 지금은 배포하지 마세요(배포 동결 권고).\n"
            + "\n".join(f"- {x}" for x in lines[1:])
            + "\n(이유가 풀린 뒤 다시 물어 주세요. 배포 Agent는 배포하지 않아요.)")


class RewardExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        try:
            async with httpx.AsyncClient(timeout=60) as http:
                answer = await reward_answer(context.get_user_input(), http)
        except (httpx.HTTPError, KeyError, ValueError) as e:
            answer = f"보상 화면 API를 읽지 못했어요({console_url()}): {e}"
        await event_queue.enqueue_event(new_text_message(answer, context_id=context.context_id))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("cancel 미지원")


class DeployExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        try:
            answer = await deploy_answer(context.get_user_input())
        except (OSError, asyncio.TimeoutError) as e:
            answer = f"배포 전 확인을 하지 못했어요: {e!r}"
        await event_queue.enqueue_event(new_text_message(answer, context_id=context.context_id))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("cancel 미지원")


def _card(name: str, desc: str, port: int, skill: AgentSkill) -> AgentCard:
    return AgentCard(name=name, description=desc, version="1.0.0",
                     supported_interfaces=[AgentInterface(url=f"http://127.0.0.1:{port}/", protocol_binding="JSONRPC",
                                                          protocol_version="1.0")],
                     capabilities=AgentCapabilities(streaming=False),
                     default_input_modes=["text/plain"], default_output_modes=["text/plain"], skills=[skill])


def reward_card(port: int = REWARD_PORT) -> AgentCard:
    return _card("Reward Agent", "배달앱 장애 보상 Agent · 규칙(보상 정책)으로 누구에게 얼마, 등급, 승인 방법을 계산 (지급하지 않음)",
                 port, AgentSkill(id="reward_plan", name="보상안",
                                  description="장애 번호를 주면 대상 고객 수, 쿠폰 금액, 합계, 등급과 승인 방법, 지급 현황, 겹친 장애를 알려 준다. "
                                              "번호가 없으면 최근 장애 목록을 준다.",
                                  tags=["보상", "규칙"], examples=["장애 173 보상안 알려줘", "최근 장애 보상 현황"]))


def deploy_card(port: int = DEPLOY_PORT) -> AgentCard:
    return _card("Deploy Agent", "배달앱 배포 Agent · 규칙(열린 장애, 장애 시험, 최근 2분 실패율)으로 지금 배포해도 되는지 판단 (배포하지 않음)",
                 port, AgentSkill(id="deploy_check", name="배포 판단",
                                  description="지금 배포해도 되는지 배포 전 확인을 돌려 통과·멈춤과 이유를 알려 준다.",
                                  tags=["배포", "Zabbix", "규칙"], examples=["지금 배포해도 돼?"]))


def build_app(card: AgentCard, executor: AgentExecutor) -> Starlette:
    handler = DefaultRequestHandlerV2(agent_executor=executor, task_store=InMemoryTaskStore(), agent_card=card)
    return Starlette(routes=create_agent_card_routes(card) + create_jsonrpc_routes(handler, rpc_url="/"))


async def main() -> None:
    servers = [uvicorn.Server(uvicorn.Config(build_app(reward_card(), RewardExecutor()), host="127.0.0.1",
                                             port=REWARD_PORT, log_level="warning")),
               uvicorn.Server(uvicorn.Config(build_app(deploy_card(), DeployExecutor()), host="127.0.0.1",
                                             port=DEPLOY_PORT, log_level="warning"))]
    await asyncio.gather(*(s.serve() for s in servers))


if __name__ == "__main__":
    asyncio.run(main())
