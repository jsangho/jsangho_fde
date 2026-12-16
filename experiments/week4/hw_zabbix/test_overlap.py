"""부분 피해와 겹침 정책 테스트 (가짜 Zabbix, 네트워크·LLM 없음). 실행: python test_overlap.py

1) 장애를 일부만, 겹쳐서 켰을 때 실제 실패 기록이 있는 주문만 대상이 된다.
2) 실제 시간대가 겹친 장애에서 같은 고객은 가장 큰 쿠폰 하나만 받는다(차액 지급). 정책으로 바꿀 수 있다.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
os.environ["ORDER_DATA_DIR"] = tempfile.mkdtemp(prefix="hw_overlap_")

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import common as C  # noqa: E402
import console_api  # noqa: E402
import order_api  # noqa: E402
import order_mcp  # noqa: E402
import zabbix_mcp  # noqa: E402
from fake_zabbix import app as fz  # noqa: E402


class _Sync(httpx.BaseTransport):
    def __init__(self, app):
        self.tc = TestClient(app)

    def handle_request(self, request):
        r = self.tc.post(request.url.path, content=request.content, headers=dict(request.headers))
        return httpx.Response(r.status_code, content=r.content, headers=r.headers)


zabbix_mcp._client = zabbix_mcp.ZabbixClient(url="http://z/api_jsonrpc.php", token="t", transport=_Sync(fz))
api = TestClient(order_api.app, raise_server_exceptions=False)
# 아래 차액 검사는 max_per_customer 기준이다. policy.json 기본값과 상관없이 고정한다.
_file_policy = console_api.policy
console_api.policy = lambda: {**_file_policy(), "overlap_policy": "max_per_customer"}


def order(cid, store="S-01"):
    return api.post("/orders", json={"customer_id": cid, "store_id": store}).json()["order_id"]


# ---- 1) 부분 피해: 결제의 50%만 실패 + 가게 S-01만 접수 실패 (동시에)
t_s = C.iso(C.now())
assert api.post("/admin/fault", json={"mode": "error", "ratio": 0.5}).json()["mode"] == "error"
r = api.post("/admin/fault", json={"mode": "store", "stores": ["S-01"], "add": True}).json()
assert r["mode"] == "error+store" and api.get("/metrics").json()["fault_mode"] == "error+store"
assert api.post("/admin/fault", json={"mode": "error", "ratio": 0}).status_code == 400
paid_fail, store_fail, fine = set(), set(), set()
for i in range(40):
    oid = order(f"C-{i:03d}", "S-01" if i % 2 else "S-02")
    res = api.post(f"/orders/{oid}/pay")
    if res.status_code == 500:
        paid_fail.add(oid)
    elif "가게 접수 실패" in res.json()["result"]:
        store_fail.add(oid)
    else:
        fine.add(oid)
assert paid_fail and store_fail and fine, (len(paid_fail), len(store_fail), len(fine))
assert all(order_mcp.get_order(o)["store_id"] == "S-02" for o in fine)  # 다섯 번째 가게 같은 무사한 가게
pay_rows = {p["order_id"]: p["result"] for p in C.read("payments.jsonl")}
assert {o for o, res in pay_rows.items() if res == "실패"} == paid_fail
# 같은 주문은 다시 물어도 같은 답(카드사 장애처럼 주문마다 정해진다)
assert all(order_api._hit(o, "card", 0.5) for o in paid_fail) and not any(order_api._hit(o, "card", 0.5) for o in fine)

# 배차: 주문의 50%만 실패. 실패한 주문은 다시 해도 실패, 나머지는 통과
api.post("/admin/fault", json={"mode": "error", "off": True})
api.post("/admin/fault", json={"mode": "store", "off": True})
assert api.get("/metrics").json()["fault_mode"] == "none"
cooked = []
for i in range(30):
    oid = order(f"C-{100 + i:03d}", "S-03")
    api.post(f"/orders/{oid}/pay")
    api.post(f"/orders/{oid}/advance")  # 조리 시작
    cooked.append(oid)
api.post("/admin/fault", json={"mode": "dispatch", "ratio": 0.5, "add": True})
late = {o for o in cooked if api.post(f"/orders/{o}/advance").status_code == 503}
assert late and len(late) < len(cooked)
assert all(api.post(f"/orders/{o}/advance").status_code == 503 for o in late)  # 다시 해도 실패
api.post("/admin/fault", json={"mode": "none"})
t_e = C.iso(C.now())

aff = lambda cause: {a["order_id"] for a in order_mcp.find_affected_impl(t_s, t_e, cause=cause)["affected_orders"]}  # noqa: E731
assert aff("payment") == paid_fail
assert aff("store") == store_fail
assert aff("dispatch") == late

# ---- 2) 겹침 정책: 결제 오류 2001(19:00~19:05)과 배차 지연 2002(19:03~19:12)가 겹친다
def cached(eid, name, start, end, customers):
    s, e = int(C.parse(start).timestamp()), int(C.parse(end).timestamp())
    inc = {"eventid": eid, "name": name, "severity": 4, "severity_name": "높음", "hosts": ["fake-order-api"],
           "clock": s + 150, "r_clock": e - 30, "start": start, "end": end, "resolved": True,
           "duration_sec": e - s - 180}
    aff = [{"order_id": f"O-{eid}-{c}", "customer_id": c, "amount": 18000,
            "reasons": ["결제 실패"] if eid == "2001" else ["배차 지연"]} for c in customers]
    fx = {"eventid": eid, "incident": inc, "window": {"start": start, "end": end, "method": "history"},
          "history": [], "range": {"from": s - 600, "to": e + 300}, "blips": [], "affected": aff,
          "details": {a["order_id"]: {"order_id": a["order_id"], "store": "골목김밥 연남점", "menu": "참치김밥",
                                      "amount": 18000, "created_at": start} for a in aff}}
    d = C.data_dir() / "plan_cache"
    d.mkdir(exist_ok=True)
    (d / f"{eid}.json").write_text(json.dumps(fx, ensure_ascii=False), encoding="utf-8")


cached("2001", "결제 실패율이 2분 넘게 50%를 넘음", "2026-12-15T19:00:00+09:00", "2026-12-15T19:05:00+09:00",
       ["C-901", "C-902", "C-903"])
cached("2002", "배차 실패율이 2분 넘게 50%를 넘음", "2026-12-15T19:03:00+09:00", "2026-12-15T19:12:00+09:00",
       ["C-902", "C-903", "C-904"])
cached("2003", "가게 접수 실패율이 2분 넘게 50%를 넘음", "2026-12-15T19:12:00+09:00", "2026-12-15T19:16:00+09:00",
       ["C-903"])  # 2002가 끝나는 순간 시작: 겹치지 않는다

p1 = api.get("/console/api/incidents/2001").json()
assert [o["eventid"] for o in p1["overlapping"]] == ["2002"] and p1["overlap_customers"] == 2
assert [c["amount"] for c in p1["customers"]] == [3000, 3000, 3000]  # 아직 아무도 안 받음
p3 = api.get("/console/api/incidents/2003").json()
assert p3["overlapping"] == [] and p3["customers"][0]["amount"] == 5000

# 배차 지연(2,000원)을 먼저 지급 → 결제 오류에서는 겹친 고객에게 차액 1,000원만
r = api.post("/console/api/incidents/2002/rewards", json={}).json()
assert r["issued"] == 3 and r["amount"] == 6000, r
p1 = api.get("/console/api/incidents/2001").json()
amt = {c["customer_id"]: c["amount"] for c in p1["customers"]}
assert amt == {"C-901": 3000, "C-902": 1000, "C-903": 1000}, amt
assert p1["total"] == 5000 and p1["tier"] == "T1"
c2 = next(c for c in p1["customers"] if c["customer_id"] == "C-902")
assert c2["overlaps"] == [{"eventid": "2002", "label": "배차 지연", "coupon": 2000, "paid": 2000}] and c2["full"] == 3000
r = api.post("/console/api/incidents/2001/rewards", json={}).json()
assert r["amount"] == 5000
paid = {}
for x in C.read("rewards.jsonl"):
    paid[x["customer_id"]] = paid.get(x["customer_id"], 0) + x["amount"]
assert paid == {"C-901": 3000, "C-902": 3000, "C-903": 3000, "C-904": 2000}  # 고객당 가장 큰 쿠폰 하나

# 반대 순서: 결제 오류(3,000원)를 먼저 주면 배차 지연에서는 겹친 고객이 '겹친 장애에서 보상됨'(0원)
for f in ("rewards.jsonl", "approvals.jsonl"):
    (C.data_dir() / f).unlink()
api.post("/console/api/incidents/2001/rewards", json={})
p2 = api.get("/console/api/incidents/2002").json()
st = {c["customer_id"]: (c["amount"], c["status"]) for c in p2["customers"]}
assert st == {"C-902": (0, "겹친 장애에서 보상됨"), "C-903": (0, "겹친 장애에서 보상됨"), "C-904": (2000, "지급 전")}, st
assert p2["remaining"] == 1
r = api.post("/console/api/incidents/2002/rewards", json={}).json()
assert r["issued"] == 1 and r["amount"] == 2000
assert api.get("/console/api/incidents/2002").json()["remaining"] == 0

# 정책을 '장애마다 따로'로 바꾸면 깎지 않는다
for f in ("rewards.jsonl", "approvals.jsonl"):
    (C.data_dir() / f).unlink()
api.post("/console/api/incidents/2001/rewards", json={})
orig = console_api.policy
console_api.policy = lambda: {**orig(), "overlap_policy": "per_incident"}
p2 = api.get("/console/api/incidents/2002").json()
assert [c["amount"] for c in p2["customers"]] == [2000, 2000, 2000] and p2["overlap_policy"] == "per_incident"
console_api.policy = orig

# 숨긴 장애는 겹침 계산에서 빠진다
(C.data_dir() / "hidden_incidents.json").write_text('["2002"]', encoding="utf-8")
assert api.get("/console/api/incidents/2001").json()["overlapping"] == []
print("모두 통과")
