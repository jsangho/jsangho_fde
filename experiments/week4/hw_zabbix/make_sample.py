"""샘플 기록 만들기: 2026-12-15 17:40~18:40 주문 40건, 18:00~18:12:30 장애(가짜 Zabbix 1001과 같은 시간대).

장애 시간대 결제는 실패하고 system이 취소한다. 장애 직후 일부 주문은 배달이 늦는다.
실행: python make_sample.py   (data/ 폴더의 기존 기록을 지우고 다시 만든다)
"""
import random
from datetime import datetime, timedelta

import common as C

random.seed(7)
START = datetime(2026, 12, 15, 17, 40, tzinfo=C.KST)
FAIL_S = datetime(2026, 12, 15, 18, 0, tzinfo=C.KST)
FAIL_E = datetime(2026, 12, 15, 18, 12, 30, tzinfo=C.KST)

for f in ("orders.jsonl", "order_events.jsonl", "payments.jsonl"):
    (C.data_dir() / f).unlink(missing_ok=True)

for i in range(40):
    t = START + timedelta(seconds=i * 90)
    oid, cust = f"O-{1000 + i}", f"C-{random.randint(1, 25):03d}"
    o = {"order_id": oid, "customer_id": cust, "store_id": f"S-{random.randint(1, 5):02d}",
         "rider_id": f"R-{random.randint(1, 10):02d}", "created_at": C.iso(t),
         "amount": random.choice([12000, 18000, 24000, 31000]), "status": "결제 대기"}
    C.append("orders.jsonl", o)
    pay_t = t + timedelta(seconds=20)
    failed = FAIL_S <= pay_t <= FAIL_E
    C.append("payments.jsonl", {"payment_id": f"P-{1000 + i}", "order_id": oid, "ts": C.iso(pay_t),
                                "result": "실패" if failed else "성공", "amount": o["amount"]})
    ev = lambda ts, e, actor, reason="": C.append("order_events.jsonl", {  # noqa: E731
        "order_id": oid, "ts": C.iso(ts), "event": e, "actor": actor, "reason": reason})
    if failed:
        ev(pay_t, "취소", "system", "payment_error")
        C.append("orders.jsonl", {**o, "status": "취소"})
        continue
    late = FAIL_E < t < FAIL_E + timedelta(minutes=10)  # 장애 직후 밀린 주문은 늦게 배달
    ev(pay_t, "접수", "store")
    ev(pay_t + timedelta(minutes=3), "조리 시작", "store")
    ev(pay_t + timedelta(minutes=15), "픽업", "rider")
    ev(pay_t + timedelta(minutes=55 if late else 30), "배달 완료", "rider")
    C.append("orders.jsonl", {**o, "status": "배달 완료"})

print("샘플 기록을 만들었다:", C.data_dir())
