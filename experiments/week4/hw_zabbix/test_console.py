"""운영자 콘솔 API 테스트 (네트워크·LLM 없음, 임시 폴더). 샘플 기록 + 가짜 Zabbix.

실행: python test_console.py   (통과하면 "모두 통과")
"""
import os
import runpy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
os.environ["ORDER_DATA_DIR"] = tempfile.mkdtemp(prefix="hw_console_")
runpy.run_path(str(HERE / "make_sample.py"))  # 18:00~18:12:30 장애 샘플

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import common as C  # noqa: E402
import order_api  # noqa: E402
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
import console_api as _ca  # noqa: E402
_ca._now = lambda: 1797325200.0  # 가짜 장애 1001 시작 시각에 고정(실제 날짜가 지나도 '아직 저장 전'으로 시험)

page = api.get("/console")
assert page.status_code == 200 and "장애 보상" in page.text

st = api.get("/console/api/status").json()
assert st["zabbix"] == "ok" and [p["eventid"] for p in st["open_problems"]] == ["1003"]

lst = api.get("/console/api/incidents").json()
assert [i["eventid"] for i in lst] == ["1004", "1003", "1006", "1001"], lst
assert [i["qualifies"] for i in lst] == [True, False, True, True]  # 1003은 복구 전이라 지속 시간 없음

# 고정 보정 시간대가 이웃 장애(1001)의 실제 시간대와 겹치면 겹친 부분을 잘라낸다
w6 = zabbix_mcp.outage_window_impl(zabbix_mcp._client, "1006")
assert w6["method"] == "fixed" and w6["clipped_by"] == ["1001"], w6
assert w6["start"] == "2026-12-15T18:13:30+09:00" and w6["end"] == "2026-12-15T18:18:00+09:00", w6

d = api.get("/console/api/incidents/1001").json()
assert d["state"] == "resolved" and d["window"]["method"] == "history"
assert d["window"]["start"] == "2026-12-15T17:57:40+09:00" and d["window"]["end"] == "2026-12-15T18:13:30+09:00"
assert len(d["blips"]) == 1 and d["blips"][0]["start"] == 1797325200 - 600  # 17:50:00 (첫 샘플 17:50:10 - 10초)
n = len(d["customers"])
assert d["orders"] == 8 and n == 7, (d["orders"], n)  # 결제 오류 장애는 결제 피해만 (배달 지연 1건 제외)
assert all("결제 실패" in c["reasons"] for c in d["customers"])
assert d["total"] == 3000 * n and d["tier"] == "T1" and d["remaining"] == n
assert all(c["amount"] == 3000 for c in d["customers"])
assert d["cause"] == "payment" and d["cause_label"] == "결제 오류" and d["coupon"] == 3000
assert "17시 57분" in d["notice"]["text"] and "3,000원" in d["notice"]["text"]
c0 = d["customers"][0]
assert c0["name"] and c0["phone"].startswith("010-****-") and c0["order_details"][0]["store"].endswith("점")

assert api.get("/console/api/incidents/1003").json()["state"] == "open"
assert api.post("/console/api/incidents/1003/rewards", json={}).status_code == 409
assert api.get("/console/api/incidents/9999").status_code == 404

r = api.post("/console/api/incidents/1001/rewards", json={}).json()
assert {k: r[k] for k in ("issued", "skipped", "tier", "amount")} == {"issued": n, "skipped": 0, "tier": "T1", "amount": 3000 * n}, r
assert r["approval_id"] == "AP-1001-1"
r = api.post("/console/api/incidents/1001/rewards", json={}).json()  # 두 번 눌러도 다시 주지 않는다
assert r["issued"] == 0 and r["skipped"] == n
rows = C.read("rewards.jsonl")
assert len(rows) == n and len({(x["incident_id"], x["customer_id"]) for x in rows}) == n
assert sum(len(x["orders"]) for x in rows) == 8
assert all(x["approved_by"] == "규칙(T1)" for x in rows)
d = api.get("/console/api/incidents/1001").json()
assert d["remaining"] == 0 and all(c["status"] == "발송 대기" for c in d["customers"])
assert d["approvals"][0]["state"] == "발송 대기"

# 발송 대기 중에는 멈출 수 있고, 멈추면 다시 지급 대상이 된다
assert api.post("/console/api/approvals/AP-1001-1/cancel", json={"memo": "대상 확인"}).json()["state"] == "멈춤"
d = api.get("/console/api/incidents/1001").json()
assert d["remaining"] == n and d["approvals"][0]["state"] == "멈춤"
r = api.post("/console/api/incidents/1001/rewards", json={}).json()
assert r["issued"] == n and r["approval_id"] == "AP-1001-2"
# 발송 시각이 지나면 멈출 수 없다
import console_api  # noqa: E402
import time as _t  # noqa: E402
real = _t.time
console_api.time.time = lambda: real() + 400
assert api.get("/console/api/incidents/1001").json()["customers"][0]["status"] == "발송됨"
assert api.post("/console/api/approvals/AP-1001-2/cancel", json={}).status_code == 409
console_api.time.time = real
assert api.post("/console/api/approvals/AP-9/cancel", json={}).status_code == 404

# 같은 주문은 어느 장애에서든 한 번만: 1001에서 보상한 주문은 다른 장애 계산에서 빠진다
other = console_api._rewarded_orders("다른 장애")
assert len(other) == 8 and set(other.values()) == {"1001"}
assert console_api._rewarded_orders("1001") == {}
assert [i["rewarded"] for i in api.get("/console/api/incidents").json() if i["eventid"] == "1001"] == [n]

# 숨긴 장애는 목록에서 빠진다
(C.data_dir() / "hidden_incidents.json").write_text('["1006"]', encoding="utf-8")
assert "1006" not in [i["eventid"] for i in api.get("/console/api/incidents").json()]

# 보류 메모
assert api.post("/console/api/incidents/1004/hold", json={"memo": ""}).status_code == 400
assert api.post("/console/api/incidents/1004/hold", json={"memo": "결제사 확인 중"}).status_code == 200
assert api.get("/console/api/incidents/1004").json()["holds"][0]["memo"] == "결제사 확인 중"

# T2: 상담원 명단과 PIN
import json as _json  # noqa: E402
salt = "00" * 16
(C.data_dir() / "staff.json").write_text(_json.dumps([{"name": "김상담", "salt": salt,
                                                         "pin_hash": console_api.pin_hash("123456", salt)}]))
assert api.get("/console/api/status").json()["staff"] == ["김상담"]
orig = console_api.policy
console_api.policy = lambda: {**orig(), "t1_max_customers": 0}
d2 = api.get("/console/api/incidents/1004").json()  # 이력 없음 → 고정 보정
assert d2["window"]["method"] == "fixed"
for f in ("rewards.jsonl", "approvals.jsonl", "cancels.jsonl"):  # 1001을 처음부터 T2로 다시 (임시 폴더)
    (C.data_dir() / f).unlink(missing_ok=True)
d2 = api.get("/console/api/incidents/1001").json()
assert d2["customers"] and d2["tier"] == "T2", d2.get("tier")
assert api.post("/console/api/incidents/1001/rewards", json={}).status_code == 400
assert api.post("/console/api/incidents/1001/rewards", json={"approver": "아무개", "pin": "123456"}).status_code == 403
assert api.post("/console/api/incidents/1001/rewards", json={"approver": "김상담", "pin": "000000"}).status_code == 403
console_api._fails.clear()
r = api.post("/console/api/incidents/1001/rewards", json={"approver": "김상담", "pin": "123456"}).json()
assert r["issued"] == len(d2["customers"]) and r["tier"] == "T2"
assert all(x["approved_by"] == "김상담" for x in C.read("rewards.jsonl"))
for _ in range(5):  # 5번 틀리면 잠금
    api.post("/console/api/incidents/1001/rewards", json={"approver": "김상담", "pin": "999999"})
assert api.post("/console/api/incidents/1001/rewards", json={"approver": "김상담", "pin": "123456"}).status_code == 429
console_api._fails.clear()
console_api.policy = lambda: {**orig(), "t2_max_total": 0, "t1_max_total": -1}
assert api.post("/console/api/incidents/1001/rewards", json={"approver": "김상담", "pin": "123456"}).status_code == 403  # T3
console_api.policy = orig

# 끝난 장애의 결과 캐시: 복구 5분 전에는 저장하지 않고, 지난 뒤 한 번만 계산해 저장한다
assert not (C.data_dir() / "plan_cache").exists()  # 가짜 장애는 '지금'보다 미래라 아직 저장 안 됨
before = api.get("/console/api/incidents/1001").json()
assert before["cached"] is False
console_api._now = lambda: 4e9
d = api.get("/console/api/incidents/1001").json()
assert d["cached"] is True and (C.data_dir() / "plan_cache" / "1001.json").exists()
n_orders = d["orders"]
# 저장 뒤에는 기록이 늘어도(시간대 안 결제 실패를 하나 더 써도) 다시 계산하지 않는다
C.append("payments.jsonl", {"payment_id": "P-X", "order_id": d["customers"][0]["orders"][0],
                            "ts": "2026-12-15T18:05:00+09:00", "result": "실패", "amount": 1})
C.append("orders.jsonl", {"order_id": "O-NEW", "customer_id": "C-999", "store_id": "S-01", "rider_id": "R-01",
                          "created_at": "2026-12-15T18:05:00+09:00", "amount": 12000, "status": "취소"})
C.append("payments.jsonl", {"payment_id": "P-Y", "order_id": "O-NEW", "ts": "2026-12-15T18:05:01+09:00",
                            "result": "실패", "amount": 12000})
assert api.get("/console/api/incidents/1001").json()["orders"] == n_orders
# 지급 상태 같은 바뀌는 값은 저장된 결과와 따로 매번 읽는다
assert api.get("/console/api/incidents/1001").json()["customers"][0]["status"] == "발송 대기"
# Zabbix가 꺼져도 저장된 장애는 열린다
real_client = zabbix_mcp._client
zabbix_mcp._client = zabbix_mcp.ZabbixClient(url="http://127.0.0.1:9/api_jsonrpc.php", token="t")
assert api.get("/console/api/incidents/1001").json()["cached"] is True
zabbix_mcp._client = real_client
# 저장 파일을 지우면 다시 계산한다(새 주문 O-NEW가 들어온다)
(C.data_dir() / "plan_cache" / "1001.json").unlink()
assert api.get("/console/api/incidents/1001").json()["orders"] == n_orders + 1
# 기록 근처만 읽기: 장애 시작 1분 전보다 이른 결제 줄은 풀지 않는다
assert all(x["ts"] >= "2026-12-15T17:56:40+09:00"
           for x in C.read("payments.jsonl", "2026-12-15T17:56:40+09:00"))
assert len(C.read("payments.jsonl", "2026-12-15T17:56:40+09:00")) < len(C.read("payments.jsonl"))
console_api._now = lambda: 4e9  # 되돌리기 확인까지 캐시를 쓴다

# 시연 되돌리기: 지급 기록만 백업으로 옮기고, 다시 지급할 수 있게 된다
import reset_demo  # noqa: E402
assert reset_demo.main(False) and (C.data_dir() / "rewards.jsonl").exists()  # --yes 없으면 그대로
moved = reset_demo.main(True)
assert "rewards.jsonl" in moved and not (C.data_dir() / "rewards.jsonl").exists()
assert list((C.data_dir() / "demo_backup").glob("*/rewards.jsonl"))
assert (C.data_dir() / "staff.json").exists() and (C.data_dir() / "orders.jsonl").exists()
assert (C.data_dir() / "plan_cache" / "1001.json").exists()  # 결과 캐시는 그대로 둔다
assert api.get("/console/api/incidents/1001").json()["remaining"] > 0
assert reset_demo.main(True) == []
C.append("holds.jsonl", {"x": 1}); reset_demo.main(True)
C.append("holds.jsonl", {"x": 2}); reset_demo.main(True)  # 같은 초에 다시: 앞 백업을 덮지 않는다
assert sum(1 for f in (C.data_dir() / "demo_backup").glob("*/holds.jsonl")) >= 3

# 공개 주소(Caddy가 X-Afterbell-Public: 1을 붙임)는 읽기 전용: 조회는 되고 지급·멈춤·보류는 403
PUB = {"X-Afterbell-Public": "1"}
st = api.get("/console/api/status", headers=PUB).json()
assert st["readonly"] is True and st["staff"] == []
assert api.get("/console/api/status").json()["readonly"] is False
assert api.get("/console/api/incidents", headers=PUB).status_code == 200
assert api.get("/console", headers=PUB).status_code == 200
n_before = len(C.read("rewards.jsonl"))
assert api.post("/console/api/incidents/1001/rewards", json={}, headers=PUB).status_code == 403
assert api.post("/console/api/incidents/1001/hold", json={"memo": "x"}, headers=PUB).status_code == 403
assert api.post("/console/api/approvals/AP-1001-1/cancel", json={"memo": "x"}, headers=PUB).status_code == 403
assert len(C.read("rewards.jsonl")) == n_before
assert api.post("/console/api/incidents/1001/rewards", json={}, headers={"X-Afterbell-Public": "0"}).status_code != 403
print("모두 통과")
