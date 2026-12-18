"""기록 정리와 주문 번호 테스트 (2026-12-18). 실행: python test_rotate.py

- rotate_data: 오래된 줄은 archive로, 저장된 장애 ±2시간·진행 중 주문·최근 줄은 남긴다. 옮긴 번호는 id_floor에.
- order_api._start_seq: 기록과 id_floor의 가장 큰 번호 다음부터(다시 시작해도 번호가 겹치지 않음).
"""
import gzip
import json
import os
import tempfile
from datetime import timedelta
from pathlib import Path

os.environ["ORDER_DATA_DIR"] = tempfile.mkdtemp(prefix="hw_rotate_")

import common as C  # noqa: E402
import rotate_data as RD  # noqa: E402

d = C.data_dir()
now = C.now()
old = now - timedelta(days=5)                       # 오래된 날
inc = now - timedelta(days=4)                       # 저장된 장애가 있던 날
ago = lambda t, **kw: C.iso(t + timedelta(**kw))    # noqa: E731


def order(oid, t, status):
    C.append("orders.jsonl", {"order_id": oid, "customer_id": "C-1", "store_id": "S-01", "rider_id": "R-01",
                              "created_at": t, "amount": 1000, "status": status})


# 오래되고 끝난 주문(옮김), 오래됐지만 진행 중(남김), 장애 시간대 근처(남김), 최근(남김)
order("O-100", ago(old), "결제 대기"); order("O-100", ago(old), "배달 완료")
order("O-101", ago(old), "결제 대기"); order("O-101", ago(old), "조리 시작")
order("O-102", ago(inc, minutes=-90), "결제 대기"); order("O-102", ago(inc, minutes=-90), "취소")
order("O-103", ago(now, hours=-1), "결제 대기")
for oid, t in (("O-100", ago(old, minutes=5)), ("O-101", ago(old, minutes=5)), ("O-102", ago(inc, minutes=1)),
               ("O-103", ago(now, minutes=-50))):
    C.append("order_events.jsonl", {"order_id": oid, "ts": t, "event": "접수", "actor": "store", "reason": ""})
C.append("payments.jsonl", {"payment_id": "P-900", "order_id": "O-100", "ts": ago(old, minutes=1), "result": "성공", "amount": 1})
C.append("payments.jsonl", {"payment_id": "P-901", "order_id": "O-103", "ts": ago(now, minutes=-55), "result": "성공", "amount": 1})
(d / "plan_cache").mkdir()
(d / "plan_cache" / "173.json").write_text(json.dumps({"window": {"start": ago(inc), "end": ago(inc, minutes=10)}}))

# 0) 정리 전: 번호는 기록의 가장 큰 번호 다음
import order_api as A  # noqa: E402
assert A._start_seq() == 902

# 1) 미리 보기: 줄 수만, 파일은 그대로
before = {n: (d / n).read_text() for n in RD.FILES}
r = RD.run(2, yes=False)
assert r["orders.jsonl"] == {"kept": 5, "moved": 2}, r
assert r["order_events.jsonl"] == {"kept": 3, "moved": 1} and r["payments.jsonl"] == {"kept": 1, "moved": 1}, r
assert r["_"]["windows"] == 1 and r["_"]["open_orders"] == 2  # O-101(조리 시작), O-103(결제 대기)
assert {n: (d / n).read_text() for n in RD.FILES} == before and not (d / "archive").exists()

# 2) 실제로: 남길 줄만 남고, 옮긴 줄은 archive에, 가장 큰 옮긴 번호는 id_floor
A._active()  # 주문 API 색인을 정리 전 파일로 만들어 둔다
r = RD.run(2, yes=True)
assert {o["order_id"] for o in C.read("orders.jsonl")} == {"O-101", "O-102", "O-103"}
assert {e["order_id"] for e in C.read("order_events.jsonl")} == {"O-101", "O-102", "O-103"}
assert [p["payment_id"] for p in C.read("payments.jsonl")] == ["P-901"]
arc = sorted((d / "archive").glob("*.gz"))
assert len(arc) == 3
moved = [json.loads(x) for f in arc for x in gzip.open(f, "rt", encoding="utf-8").read().splitlines()]
assert sorted(m.get("payment_id") or m["order_id"] for m in moved) == ["O-100", "O-100", "O-100", "P-900"], moved
assert (d / "id_floor").read_text() == "900" and not list(d.glob("*.tmp"))

# 3) 주문 API: 바뀐 파일을 다시 읽어 진행 중 주문을 그대로 안다, 번호는 겹치지 않는다
assert set(A._active()) == {"O-101", "O-103"}
(d / "id_floor").write_text("5000")  # 예: 아주 큰 번호를 옮겼다면
assert A._start_seq() == 5001

# 4) 한 번 더 돌려도 옮길 것이 없다(남은 줄은 그대로), archive 파일은 새로 안 생김
r = RD.run(2, yes=True)
assert r["orders.jsonl"]["moved"] == 0 and len(list((d / "archive").glob("*.gz"))) == 3
print("모두 통과")
