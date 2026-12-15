"""배포 Agent → 장애 조사 Agent (A2A 클라이언트, 3강 실습 07의 talk.py 구조).

deploy.sh가 배포를 멈추거나(1) 되돌리기를 권할 때(2) 부른다. 배포 판정(규칙)을 받아
장애 조사 Agent의 Agent Card를 읽고, A2A SendMessage로 조사를 맡긴 뒤 보고를 출력한다.
판정 자체는 바꾸지 않는다(멈출지, 되돌릴지는 규칙이 정한다. LLM은 조사와 설명만).

    python deploy_agent.py '<deploy_guard가 남긴 판정 JSON 한 줄>'
환경변수: INVESTIGATOR_URL(기본 http://127.0.0.1:9002)
"""
import asyncio
import json
import os
import sys
import uuid

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.client.errors import A2AClientError
from a2a.helpers import get_stream_response_text, new_text_message
from a2a.types import Role, SendMessageRequest

URL = os.environ.get("INVESTIGATOR_URL", "http://127.0.0.1:9002")


def question(verdict: dict) -> str:
    """배포 판정을 조사 요청 문장으로 바꾼다."""
    step = {"precheck": "배포 전 확인에서 배포를 멈췄어", "watch": "배포 뒤 감시에서 되돌리기를 권했어"}.get(
        verdict.get("step"), "배포 점검에서 문제가 나왔어")
    end = verdict.get("until") or verdict.get("ts", "")
    start = verdict.get("since") or end
    reasons = "; ".join(verdict.get("reasons", [])) or "이유 없음"
    if verdict.get("step") == "precheck":  # 배포 전 확인은 직전 2분을 본다
        start = f"{end}의 2분 전"
    return (f"나는 배포 Agent야. {step}. 조사 구간은 {start} ~ {end}이고, 이 구간 밖(특히 뒤)의 장애는 섞지 마. "
            f"규칙이 찾은 이유: {reasons}. "
            "check_deploy(since, until을 이 구간으로), get_fail_rate_history, find_affected로 조사해서 "
            "1) 어떤 사유가 나빠졌는지 2) 실제로 실패가 난 시간 3) 피해 주문 수, 고객 수, '피해 주문 금액'과 '보상액(예상)'을 3줄로 보고해줘. "
            "find_affected는 cause를 그 사유로 주고, 숫자는 summary 값(damaged_order_amount, reward_amount)을 그대로 옮겨. 직접 더하거나 곱하지 마. "
            "피해 주문 금액은 손님이 낸 주문 값이고 보상액은 쿠폰이라 서로 다른 돈이다. "
            "Zabbix 장애로 잡히지 않았으면 그렇다고 말해줘. "
            "마지막 한 줄: 배포 뒤에 시작됐는지, 배포 전부터 있었는지 판단과 근거.")


async def ask(client, text: str) -> str:
    msg = new_text_message(text, context_id=str(uuid.uuid4()), role=Role.ROLE_USER)
    answer = ""
    async for resp in client.send_message(SendMessageRequest(message=msg)):
        answer += get_stream_response_text(resp)
    return answer


async def investigate(verdict: dict, url: str | None = None, http: httpx.AsyncClient | None = None) -> tuple[str, str]:
    """(조사 Agent 이름 · skill, 보고)를 돌려준다."""
    url = url or URL
    own = http is None
    http = http or httpx.AsyncClient(timeout=180)
    try:
        card = await A2ACardResolver(http, url).get_agent_card()
        client = await create_client(card, client_config=ClientConfig(streaming=False, httpx_client=http))
        return f"{card.name} · skill={card.skills[0].name}", await ask(client, question(verdict))
    finally:
        if own:
            await http.aclose()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 64
    verdict = json.loads(argv[1])
    try:
        who, report = asyncio.run(investigate(verdict))
    except (A2AClientError, httpx.HTTPError, OSError) as e:  # 조사 Agent가 꺼져 있어도 배포 판정은 그대로 둔다
        print(f"장애 조사 Agent에 연결하지 못했어요({URL}): {e}")
        return 3
    print(f"A2A → {who}")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
