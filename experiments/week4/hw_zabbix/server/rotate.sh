#!/usr/bin/env bash
# 오래된 주문·결제·이벤트 기록 정리 (hermes에서 실행, 2026-12-18). 자세한 규칙은 rotate_data.py.
# 쓰는 중인 파일을 바꾸지 않도록 부하 생성기를 잠깐 멈추고, 끝나면(실패해도) 다시 켠다.
#   ~/hw_zabbix/server/rotate.sh            # 2일보다 오래된 기록을 archive/로 (저장된 장애 ±2시간, 진행 중 주문은 남김)
#   DAYS=3 ~/hw_zabbix/server/rotate.sh
#   DRY=1 ~/hw_zabbix/server/rotate.sh      # 옮길 줄 수만
# 매일 cron: 30 4 * * * flock -n /tmp/hwzbx-rotate.lock ~/hw_zabbix/server/rotate.sh >> ~/hw_zabbix/rotate.log 2>&1
set -uo pipefail
cd "$(dirname "$0")"
DAYS="${DAYS:-2}"
echo "== $(TZ=Asia/Seoul date '+%F %T') 기록 정리 (DAYS=$DAYS)"
if [ "${DRY:-0}" = "1" ]; then
  docker exec hwzbx-order-api python rotate_data.py --days "$DAYS"; exit $?
fi
FM=$(curl -sf http://127.0.0.1:8090/metrics | python3 -c "import json,sys; print(json.load(sys.stdin).get('fault_mode','?'))" 2>/dev/null)
if [ "$FM" != "none" ]; then echo "장애 시험 중이거나 주문 API 응답 없음(fault_mode=$FM). 정리하지 않는다."; exit 1; fi
trap 'docker compose start loadgen >/dev/null 2>&1 && echo "부하 생성기 다시 켬"' EXIT
docker compose stop loadgen >/dev/null 2>&1 && echo "부하 생성기 멈춤"
sleep 3
docker exec hwzbx-order-api python rotate_data.py --days "$DAYS" --yes
