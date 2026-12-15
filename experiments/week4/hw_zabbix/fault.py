"""장애 스위치 켜고 끄기 (컨테이너 안에서 실행, 토큰은 환경변수에서 읽는다).

    docker exec hwzbx-order-api python fault.py error              # 결제 오류 (모든 결제), 다른 장애는 끔
    docker exec hwzbx-order-api python fault.py store              # 가게 접수 오류 (모든 가게)
    docker exec hwzbx-order-api python fault.py dispatch           # 배차 지연 (모든 주문)
    docker exec hwzbx-order-api python fault.py slow 3             # 결제 응답 3초 지연
    docker exec hwzbx-order-api python fault.py none               # 모두 끔
    docker exec hwzbx-order-api python fault.py metrics            # 지금 지표

일부만, 겹쳐서 (실제 장애처럼):
    python fault.py add error 0.8                 # 결제의 80%만 실패, 켜진 다른 장애는 그대로
    python fault.py add dispatch 0.75             # 주문의 75%만 배차 실패
    python fault.py add store S-01,S-02,S-03      # 이 가게들만 접수 실패
    python fault.py off dispatch                  # 배차 지연만 끔
"""
import os
import sys

import httpx

API = os.environ.get("ORDER_API", "http://127.0.0.1:8090")


def send(mode: str, arg: str | None = None, add: bool = False, off: bool = False):
    body = {"mode": mode, "add": add, "off": off, "token": os.environ.get("ORDER_ADMIN_TOKEN", "")}
    if arg and mode in ("error", "dispatch"):
        body["ratio"] = float(arg)
    elif arg and mode == "store":
        body["stores"] = [s for s in arg.split(",") if s]
    elif arg and mode == "slow":
        body["delay"] = float(arg)
    r = httpx.post(f"{API}/admin/fault", json=body)
    print(r.status_code, r.json())
    return r


if __name__ == "__main__":
    a = sys.argv[1:] or ["metrics"]
    if a[0] == "metrics":
        print(httpx.get(f"{API}/metrics").json())
    elif a[0] in ("add", "off"):
        send(a[1], a[2] if len(a) > 2 else None, add=a[0] == "add", off=a[0] == "off")
    else:
        send(a[0], a[1] if len(a) > 1 else None)
