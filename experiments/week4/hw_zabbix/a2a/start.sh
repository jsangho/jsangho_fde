#!/usr/bin/env bash
# A2A 에이전트를 띄운다. 이미 떠 있으면 그대로 둔다.
#   장애 조사 Agent(127.0.0.1:9002)          → investigator_server.py, server.pid
#   보상 Agent(9003) + 배포 Agent(9004, 규칙) → rule_agents.py, rules.pid (총괄 Agent용, 2026-12-18)
#   개발 Agent(9005, LLM: 코드 읽기만)        → dev_server.py, dev.pid (2026-12-18)
#   고객 안내 Agent(9006, 규칙 + LLM 초안)    → cs_server.py, cs.pid (2026-12-18)
#   가게·라이더 연락 Agent(9007, 규칙)         → partner_server.py, partner.pid (2026-12-18)
#   총괄 실행 서버(보상 화면 버튼용, 도커 네트워크 게이트웨이:9010만) → lead_server.py, lead.pid (2026-12-18)
#   처음 한 번: python3 -m venv ~/hw_zabbix/a2a/.venv && ~/hw_zabbix/a2a/.venv/bin/pip install -r ~/hw_zabbix/a2a/requirements.txt
#   끄기: kill "$(cat ~/hw_zabbix/a2a/server.pid)" "$(cat ~/hw_zabbix/a2a/rules.pid)" "$(cat ~/hw_zabbix/a2a/dev.pid)" "$(cat ~/hw_zabbix/a2a/cs.pid)" "$(cat ~/hw_zabbix/a2a/partner.pid)" "$(cat ~/hw_zabbix/a2a/lead.pid)"
cd "$(dirname "$0")"
up() { curl -sf -o /dev/null "http://127.0.0.1:$1/.well-known/agent-card.json"; }
start() {  # 이름, 포트, 스크립트, pid 파일, 로그
  if up "$2"; then echo "$1: 이미 떠 있음"; return 0; fi
  setsid nohup .venv/bin/python "$3" > "$5" 2>&1 < /dev/null &
  echo $! > "$4"
  for i in $(seq 1 20); do
    up "$2" && { echo "$1: 떴음 (pid $(cat "$4"))"; return 0; }
    sleep 0.5
  done
  echo "$1: 뜨지 않음, $5 확인"; return 1
}
start "장애 조사 Agent" 9002 investigator_server.py server.pid server.log; A=$?
start "보상·배포 Agent" 9003 rule_agents.py rules.pid rules.log; B=$?
start "개발 Agent" 9005 dev_server.py dev.pid dev.log; D=$?
start "고객 안내 Agent" 9006 cs_server.py cs.pid cs.log; E=$?
start "가게·라이더 연락 Agent" 9007 partner_server.py partner.pid partner.log; F=$?
# 총괄 실행 서버: 보상 화면(컨테이너)이 닿는 도커 네트워크 게이트웨이 주소에만 연다(바깥 주소에는 열지 않음)
GW=$(docker network inspect hwzbx_default -f '{{(index .IPAM.Config 0).Gateway}}' 2>/dev/null)
if [ -z "$GW" ]; then echo "총괄 실행 서버: 도커 네트워크 hwzbx_default를 찾지 못함"; G=1
elif curl -sf -o /dev/null "http://$GW:9010/runs/0"; then echo "총괄 실행 서버: 이미 떠 있음 ($GW:9010)"; G=0
else
  LEAD_HOST="$GW" setsid nohup .venv/bin/python lead_server.py > lead.log 2>&1 < /dev/null &
  echo $! > lead.pid; G=1
  for i in $(seq 1 20); do curl -sf -o /dev/null "http://$GW:9010/runs/0" && { echo "총괄 실행 서버: 떴음 ($GW:9010, pid $(cat lead.pid))"; G=0; break; }; sleep 0.5; done
  [ $G = 1 ] && echo "총괄 실행 서버: 뜨지 않음, lead.log 확인"
fi
exit $(( A || B || D || E || F || G ))
