"""장애 스위치 켜고 끄기 (컨테이너 안에서 실행, 토큰은 환경변수에서 읽는다).

    docker exec hwzbx-order-api python fault.py error        # 결제 오류 (결제 500)
    docker exec hwzbx-order-api python fault.py store        # 가게 접수 오류 (결제 후 자동 취소)
    docker exec hwzbx-order-api python fault.py dispatch     # 배차 지연 (라이더 배차 실패)
    docker exec hwzbx-order-api python fault.py slow 3       # 결제 응답 3초 지연
    docker exec hwzbx-order-api python fault.py none         # 정상
    docker exec hwzbx-order-api python fault.py metrics      # 지금 지표
"""
import os
import sys

import httpx

API = os.environ.get("ORDER_API", "http://127.0.0.1:8090")
mode = sys.argv[1] if len(sys.argv) > 1 else "metrics"
if mode == "metrics":
    print(httpx.get(f"{API}/metrics").json())
else:
    delay = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
    r = httpx.post(f"{API}/admin/fault", json={"mode": mode, "delay": delay,
                                               "token": os.environ.get("ORDER_ADMIN_TOKEN", "")})
    print(r.status_code, r.json())
