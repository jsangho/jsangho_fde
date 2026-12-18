"""로컬 전체 흐름 테스트 (LLM 없음, 네트워크 없음, 임시 폴더에 기록).

1) 정상 주문 → 2) 장애 스위치(error) → 결제 실패·취소 → 3) 복구 → 4) find_affected가
장애 시간대 피해 주문만 뽑는지, 5) zabbix-mcp가 발생·복구 시각을 제대로 계산하는지 확인한다.

실행: python test_local.py   (통과하면 "모두 통과")
"""
import os
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
os.environ["ORDER_DATA_DIR"] = tempfile.mkdtemp(prefix="hw_zabbix_")
os.environ.pop("ORDER_ADMIN_TOKEN", None)

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import common as C  # noqa: E402
import order_api  # noqa: E402
import order_mcp  # noqa: E402
import zabbix_mcp  # noqa: E402
from fake_zabbix import app as fake_zabbix_app  # noqa: E402

api = TestClient(order_api.app, raise_server_exceptions=False)


def order(cust):
    return api.post("/orders", json={"customer_id": cust}).json()["order_id"]


# 1) 정상: 주문 2건, 하나는 배달 완료까지
o1 = order("C-1"); assert api.post(f"/orders/{o1}/pay").status_code == 200
for _ in range(3):
    api.post(f"/orders/{o1}/advance")
assert order_mcp.get_order(o1)["status"] == "배달 완료"
assert [e["event"] for e in order_mcp.get_events(o1)] == ["접수", "조리 시작", "픽업", "배달 완료"]

# 2) 장애: 결제 500 → 실패 기록과 system 취소
t_start = C.now()
assert api.post("/admin/fault", json={"mode": "error"}).status_code == 200
o2, o3, o4 = order("C-2"), order("C-3"), order("C-2")
for o in (o2, o3, o4):
    assert api.post(f"/orders/{o}/pay").status_code == 500
m = api.get("/metrics").json()
assert m["payment_fail_rate_1m"] > 0.5 and m["fault_mode"] == "error", m
assert order_mcp.get_order(o2)["status"] == "취소"

# 3) 복구
assert api.post("/admin/fault", json={"mode": "none"}).status_code == 200
t_end = C.now()
o5 = order("C-5"); assert api.post(f"/orders/{o5}/pay").status_code == 200
assert api.post("/admin/fault", json={"mode": "bad"}).status_code == 400
assert api.post(f"/orders/{o5}/pay").status_code == 409  # 두 번 결제 불가

# 4) find_affected: 장애 시간대 주문만. 고객은 중복 없이(C-2가 두 건)
r = order_mcp.find_affected_impl(C.iso(t_start), C.iso(t_end))
sm = r["summary"]
assert sm["orders"] == len(r["affected_orders"]) and sm["customers"] == len(r["affected_customers"])
assert sm["damaged_order_amount"] == sum(x["amount"] for x in r["affected_orders"]) and "reward_amount" not in sm
sp = order_mcp.find_affected_impl(C.iso(t_start), C.iso(t_end), cause="payment")["summary"]
import json as _json  # noqa: E402
_pol = _json.loads((Path(order_mcp.__file__).parent / "policy.json").read_text(encoding="utf-8"))["overlap_policy"]
assert order_mcp.OVERLAP_NOTE[_pol] in sp["reward_note"], sp["reward_note"]  # 겹친 장애 설명이 지금 정책을 따른다
assert sp["reward_per_customer"] == 3000 and sp["reward_amount"] == 3000 * sp["customers"]
assert sp["damaged_order_amount"] != sp["reward_amount"]
ids = {a["order_id"] for a in r["affected_orders"]}
assert ids == {o2, o3, o4}, ids
assert r["affected_customers"] == ["C-2", "C-3"], r["affected_customers"]
assert all(set(a["reasons"]) == {"결제 실패", "장애 취소"} for a in r["affected_orders"])

# 가게 접수 오류: 결제는 성공, system이 store_pos_error로 자동 취소
t_s = C.now()
assert api.post("/admin/fault", json={"mode": "store"}).status_code == 200
s1, s2, s3 = order("C-7"), order("C-8"), order("C-8")
for o in (s1, s2, s3):
    r_ = api.post(f"/orders/{o}/pay")
    assert r_.status_code == 200 and "가게 접수 실패" in r_.json()["result"]
assert order_mcp.get_order(s1)["status"] == "취소"
assert api.get("/metrics").json()["store_reject_rate_1m"] > 0.5
# 배차 지연: 조리 시작까지는 되고, 픽업으로 넘어갈 때 503 + '배차 지연' 기록
assert api.post("/admin/fault", json={"mode": "none"}).status_code == 200
d1 = order("C-9"); api.post(f"/orders/{d1}/pay"); api.post(f"/orders/{d1}/advance")
assert order_mcp.get_order(d1)["status"] == "조리 시작"
assert api.post("/admin/fault", json={"mode": "dispatch"}).status_code == 200
assert api.post(f"/orders/{d1}/advance").status_code == 503
assert api.post(f"/orders/{d1}/advance").status_code == 503  # 다시 시도해도 실패
assert order_mcp.get_order(d1)["status"] == "조리 시작"
assert api.get("/metrics").json()["dispatch_fail_rate_1m"] > 0.5
assert api.post("/admin/fault", json={"mode": "none"}).status_code == 200
assert api.post(f"/orders/{d1}/advance").status_code == 200  # 복구 뒤 다시 진행
t_e = C.now()
rs = order_mcp.find_affected_impl(C.iso(t_s), C.iso(t_e), cause="store")
assert {a["order_id"] for a in rs["affected_orders"]} == {s1, s2, s3}
assert rs["affected_customers"] == ["C-7", "C-8"]
assert all(a["reasons"] == ["가게 접수 실패"] for a in rs["affected_orders"])
rd = order_mcp.find_affected_impl(C.iso(t_s), C.iso(t_e), cause="dispatch")
assert [a["order_id"] for a in rd["affected_orders"]] == [d1] and rd["affected_orders"][0]["reasons"] == ["배차 지연"]
rp = order_mcp.find_affected_impl(C.iso(t_s), C.iso(t_e), cause="payment")
assert not {a["order_id"] for a in rp["affected_orders"]} & {s1, s2, s3, d1}  # 다른 사유 피해는 섞이지 않는다

# 배달 지연: 과거에 만든 주문이 아직 배달 완료되지 않음
old = C.now() - timedelta(minutes=90)
C.append("orders.jsonl", {"order_id": "O-OLD", "customer_id": "C-9", "store_id": "S-01", "rider_id": "R-01",
                          "created_at": C.iso(old), "amount": 20000, "status": "픽업"})
r = order_mcp.find_affected_impl(C.iso(old - timedelta(minutes=1)), C.iso(old + timedelta(minutes=1)))
assert [a["order_id"] for a in r["affected_orders"]] == ["O-OLD"]
assert r["affected_orders"][0]["reasons"] == ["배달 지연"]

# 기록 필드가 설계서 표와 같은지
assert set(C.read("orders.jsonl")[0]) == {"order_id", "customer_id", "store_id", "rider_id", "created_at", "amount", "status"}
assert set(C.read("order_events.jsonl")[0]) == {"order_id", "ts", "event", "actor", "reason"}
assert set(C.read("payments.jsonl")[0]) == {"payment_id", "order_id", "ts", "result", "amount"}
assert {e["event"] for e in C.read("order_events.jsonl")} <= set(C.EVENTS)

# 5) zabbix-mcp: 가짜 Zabbix로 발생·복구 시각
# httpx.ASGITransport는 비동기 전용이라, 동기 클라이언트에는 TestClient를 transport처럼 감싼다
class _Sync(httpx.BaseTransport):
    def __init__(self, app):
        self.tc = TestClient(app)

    def handle_request(self, request):
        r = self.tc.post(request.url.path, content=request.content, headers=dict(request.headers))
        assert request.headers.get("authorization") == "Bearer t"
        return httpx.Response(r.status_code, content=r.content, headers=r.headers)


zc = zabbix_mcp.ZabbixClient(url="http://z/api_jsonrpc.php", token="t", transport=_Sync(fake_zabbix_app))
inc = zabbix_mcp.get_incident_impl(zc, "1001")
assert inc["resolved"] and inc["duration_sec"] == 750, inc
assert inc["start"] == "2026-12-15T18:00:00+09:00" and inc["end"] == "2026-12-15T18:12:30+09:00", inc
assert inc["hosts"] == ["fake-order-api"] and inc["severity_name"] == "높음"
open_inc = zabbix_mcp.get_incident_impl(zc, "1003")
assert not open_inc["resolved"] and open_inc["end"] is None
assert zabbix_mcp.get_incident_impl(zc, "9999")["error"]
probs = zabbix_mcp.list_problems_impl(zc, min_severity=5)
assert [p["eventid"] for p in probs] == ["1003"]
assert zabbix_mcp.list_problems_impl(zc, min_severity=5) and not [
    p for p in zabbix_mcp.list_problems_impl(zc, 0) if p["eventid"] == "1001"]

# 6) 실패율 이력으로 실제 장애 시간대 역산: 짧은 끊김(17:50)은 0 구간으로 끊겨 섞이지 않는다
w = zabbix_mcp.outage_window_impl(zc, "1001")
assert w["method"] == "history", w
assert w["start"] == "2026-12-15T17:57:40+09:00" and w["end"] == "2026-12-15T18:13:30+09:00", w
fx = zabbix_mcp.outage_window_impl(zc, "1004")  # 이력 없음 → 고정 보정
assert fx["method"] == "fixed" and fx["start"] == "2026-12-16T08:57:00+09:00" and fx["end"] == "2026-12-16T09:06:00+09:00", fx
assert "error" in zabbix_mcp.outage_window_impl(zc, "1003")  # 아직 복구 안 됨
h = zabbix_mcp.fail_rate_history_impl(zc, 1797325200, 1797325260)
assert len(h) == 7 and h[0]["value"] == 0.9

print("모두 통과")
