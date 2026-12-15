#!/usr/bin/env bash
# 장애 조사 Agent(A2A 서버, 127.0.0.1:9002)를 띄운다. 이미 떠 있으면 그대로 둔다.
#   처음 한 번: python3 -m venv ~/hw_zabbix/a2a/.venv && ~/hw_zabbix/a2a/.venv/bin/pip install -r ~/hw_zabbix/a2a/requirements.txt
#   끄기: kill "$(cat ~/hw_zabbix/a2a/server.pid)"
cd "$(dirname "$0")"
if curl -sf -o /dev/null http://127.0.0.1:9002/.well-known/agent-card.json; then echo "이미 떠 있음"; exit 0; fi
setsid nohup .venv/bin/python investigator_server.py > server.log 2>&1 < /dev/null &
echo $! > server.pid
for i in $(seq 1 20); do
  curl -sf -o /dev/null http://127.0.0.1:9002/.well-known/agent-card.json && { echo "떴음 (pid $(cat server.pid))"; exit 0; }
  sleep 0.5
done
echo "뜨지 않음, server.log 확인"; exit 1
