#!/usr/bin/env bash
# 배포 Agent의 배포 순서 (hermes에서 실행): Zabbix에 묻고 → 유지보수 걸고 → 배포 → 감시 → 판정.
#   ~/hw_zabbix/server/deploy.sh            # 감시 180초
#   WATCH_SEC=60 ~/hw_zabbix/server/deploy.sh
# 2026-12-15에 장애 시험 중 컨테이너를 재시작해 시험이 끊기고 장애 87이 따로 생겼다. 그 뒤 만든 순서다.
set -uo pipefail
cd "$(dirname "$0")"
G="docker exec hwzbx-order-api python deploy_guard.py"
WATCH_SEC="${WATCH_SEC:-180}"
ts() { TZ=Asia/Seoul date +%H:%M:%S; }
# 판정이 나쁘면 장애 조사 Agent에게 A2A로 조사를 맡긴다(판정은 바꾸지 않는다). 조사 Agent가 없으면 건너뛴다.
A2A_PY="$HOME/hw_zabbix/a2a/.venv/bin/python"
investigate() {
  [ "${A2A:-1}" = "0" ] && return
  [ -x "$A2A_PY" ] || { echo "(A2A 조사 Agent 없음, 건너뜀)"; return; }
  echo "$(ts) 5. 배포 Agent → 장애 조사 Agent (A2A): 왜 나빠졌는지 조사 요청"
  "$A2A_PY" "$HOME/hw_zabbix/a2a/deploy_agent.py" "$(docker exec hwzbx-order-api tail -1 /data/deploys.jsonl)"
}

echo "$(ts) 1. 배포 전 확인 (Zabbix 열린 장애, 최근 2분 실패율, 장애 시험 중인지)"
if ! $G precheck; then
  echo "$(ts) 배포를 멈춘다. 위 이유가 풀린 뒤 다시 실행한다."; investigate; exit 1
fi

echo "$(ts) 2. Zabbix 유지보수 시작 (경보 알림만 멈추고 데이터는 계속 모은다)"
MID=$($G maint-start 10 | tail -1)
end_maint() { $G maint-end "$MID" >/dev/null 2>&1 && echo "$(ts) 유지보수 끝 ($MID)"; }
trap end_maint EXIT

echo "$(ts) 3. 배포 (이전 이미지는 hwzbx-app:prev로 남긴다)"
docker image inspect hwzbx-app:latest >/dev/null 2>&1 && docker tag hwzbx-app:latest hwzbx-app:prev
START=$(date +%s)
docker compose build -q && docker compose up -d order-api loadgen 2>&1 | tail -2
for i in $(seq 1 30); do
  curl -sf -o /dev/null http://127.0.0.1:8090/health && break; sleep 1
done

echo "$(ts) 4. 배포 뒤 감시 ${WATCH_SEC}초 (Zabbix 새 장애, 사유별 실패율, 주문 API 응답)"
$G watch "$START" "$WATCH_SEC"; RC=$?
if [ $RC -eq 2 ]; then
  echo "$(ts) 되돌리려면: docker tag hwzbx-app:prev hwzbx-app:latest && docker compose up -d order-api loadgen"
  investigate
fi
exit $RC
