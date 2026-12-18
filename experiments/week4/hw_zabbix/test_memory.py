"""기록이 쌓여도 메모리를 적게 쓰는지 (2026-12-18 메모리 부족 수정). 실행: python test_memory.py

- 주문 API: 진행 중 주문만 메모리에 두고, 새로 붙은 줄만 읽는다. 끝난 주문은 그 번호 줄만 찾는다.
- common.read: until(늦은 줄 건너뜀), contains(글자 없는 줄 건너뜀).
"""
import os
import tempfile

os.environ["ORDER_DATA_DIR"] = tempfile.mkdtemp(prefix="hw_mem_")

from fastapi.testclient import TestClient  # noqa: E402

import common as C  # noqa: E402
import order_api as A  # noqa: E402

api = TestClient(A.app, raise_server_exceptions=False)
o1 = api.post("/orders", json={"customer_id": "C-1", "store_id": "S-01", "amount": 10000}).json()["order_id"]
o2 = api.post("/orders", json={"customer_id": "C-2", "store_id": "S-01", "amount": 20000}).json()["order_id"]
assert set(A._active()) == {o1, o2}

# 결제 → 진행 → 배달 완료면 메모리에서 빠진다. 끝난 주문도 예전처럼 409(404 아님)
assert api.post(f"/orders/{o1}/pay").status_code == 200
for _ in range(3):
    assert api.post(f"/orders/{o1}/advance").status_code == 200
assert o1 not in A._active() and A._find(o1)["status"] == "배달 완료"
assert api.post(f"/orders/{o1}/advance").status_code == 409
assert api.post(f"/orders/{o1}/pay").status_code == 409
assert api.post("/orders/O-없음/pay").status_code == 404

# 결제 오류로 취소된 주문도 빠진다
A.FAULTS["error"] = {"ratio": 1.0}
assert api.post(f"/orders/{o2}/pay").status_code == 500
A.FAULTS.clear()
assert A._active() == {} and A._find(o2)["status"] == "취소"

# 다른 프로세스가 붙인 줄도 읽는다 (같은 파일에 다른 프로세스가 쓴 경우)
C.append("orders.jsonl", {"order_id": "O-X", "customer_id": "C-9", "store_id": "S-01", "rider_id": "R-01",
                          "created_at": C.iso(C.now()), "amount": 1, "status": "결제 대기"})
assert "O-X" in A._active()
pos = A._idx["pos"]
# 쓰는 중인 마지막 줄(줄바꿈 없음)은 아직 읽지 않는다
f = C.data_dir() / "orders.jsonl"
with open(f, "a", encoding="utf-8") as fh:
    fh.write('{"order_id": "O-Y", "status": "결제')
assert "O-Y" not in A._active() and A._idx["pos"] == pos
with open(f, "a", encoding="utf-8") as fh:
    fh.write(' 대기", "customer_id": "C-9", "created_at": "2026-12-18T10:00:00+09:00"}\n')
assert "O-Y" in A._active()

# 파일을 새로 쓰면(reset_demo 등) 처음부터 다시 읽는다
f.unlink()
C.append("orders.jsonl", {"order_id": "O-Z", "customer_id": "C-9", "status": "결제 대기",
                          "created_at": "2026-12-18T10:00:00+09:00"})
assert set(A._active()) == {"O-Z"}

# 다른 기록 폴더로 바꾸면(테스트) 그 폴더 파일을 읽는다
os.environ["ORDER_DATA_DIR"] = tempfile.mkdtemp(prefix="hw_mem2_")
assert A._active() == {}

# common.read: until, contains
for t in ("10:00", "10:05", "10:10"):
    C.append("p.jsonl", {"order_id": f"O-{t}", "ts": f"2026-12-18T{t}:00+09:00"})
rows = C.read("p.jsonl", "2026-12-18T10:01:00+09:00", until="2026-12-18T10:06:00+09:00")
assert [r["order_id"] for r in rows] == ["O-10:05"]
assert [r["order_id"] for r in C.read("p.jsonl", contains='"O-10:10"')] == ["O-10:10"]
print("모두 통과")
