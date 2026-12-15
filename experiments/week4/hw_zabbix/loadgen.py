"""트래픽 생성기: 몇 초마다 주문을 만들고 결제한 뒤 배달을 진행한다.

주문이 없으면 결제 실패율이 늘 0이라 Zabbix가 장애를 잡을 수 없다. 그래서 같이 띄운다.
환경변수: ORDER_API (기본 http://127.0.0.1:8090), LOADGEN_INTERVAL (초, 기본 4)
"""
import os
import random
import time

import httpx

API = os.environ.get("ORDER_API", "http://127.0.0.1:8090")
INTERVAL = float(os.environ.get("LOADGEN_INTERVAL", "4"))
CUSTOMERS = int(os.environ.get("LOADGEN_CUSTOMERS", "400"))  # 손님 수 (가상)
pending: list[tuple[str, int]] = []  # (주문 번호, 남은 진행 단계)
retry: list[str] = []  # 결제 실패 뒤 다시 주문할 손님

with httpx.Client(base_url=API, timeout=15) as c:
    while True:
        try:
            # 결제가 실패한 손님은 절반쯤 바로 다시 주문한다(실제 앱에서 흔한 일)
            cid = retry.pop(0) if retry else f"C-{random.randint(1, CUSTOMERS):03d}"
            o = c.post("/orders", json={"customer_id": cid,
                                        "store_id": f"S-{random.randint(1, 5):02d}",
                                        "amount": random.choice([12000, 18000, 24000, 31000])}).json()
            r = c.post(f"/orders/{o['order_id']}/pay")
            if r.status_code == 200 and r.json().get("result") == "성공":
                pending.append((o["order_id"], 3))
            elif r.status_code == 500 and random.random() < 0.5:
                retry.append(cid)
            # 앞선 주문들을 한 단계씩 진행 (접수 → 조리 시작 → 픽업 → 배달 완료)
            nxt = []
            for oid, left in pending:
                if random.random() < 0.3:
                    if c.post(f"/orders/{oid}/advance").status_code == 200:
                        left -= 1  # 배차 실패(503)면 그 단계에 머물렀다가 다음에 다시 시도
                if left > 0:
                    nxt.append((oid, left))
            pending = nxt[-200:]
        except httpx.HTTPError as e:
            print("요청 실패:", e, flush=True)
        time.sleep(INTERVAL)
