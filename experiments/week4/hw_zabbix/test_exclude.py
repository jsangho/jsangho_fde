"""고객별로 빼고 지급 테스트 (네트워크·LLM 없음, 임시 폴더). 샘플 장애 1001(T1, 고객 7명).

실행: python test_exclude.py   (통과하면 "모두 통과")
"""
import os
import runpy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
os.environ["ORDER_DATA_DIR"] = tempfile.mkdtemp(prefix="hw_exclude_")
runpy.run_path(str(HERE / "make_sample.py"))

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
URL = "/console/api/incidents/1001/rewards"

d = api.get("/console/api/incidents/1001").json()
cs = [c["customer_id"] for c in d["customers"]]
assert len(cs) == 7 and d["remaining"] == 7 and d["excluded_count"] == 0
assert d["exclude_reasons"][0] == "이미 개별 보상함" and all(c["excluded"] is None for c in d["customers"])
a, b = cs[0], cs[1]

# 잘못된 요청: 사유 없음 · 목록에 없는 사유 · 기타인데 메모 없음 · 대상이 아닌 고객 → 아무것도 기록하지 않는다
assert api.post(URL, json={"exclude": [{"customer_id": a, "reason": ""}]}).status_code == 400
assert api.post(URL, json={"exclude": [{"customer_id": a, "reason": "그냥"}]}).status_code == 400
assert api.post(URL, json={"exclude": [{"customer_id": a, "reason": "기타"}]}).status_code == 400
assert api.post(URL, json={"exclude": [{"customer_id": "C-없음", "reason": "중복 계정"}]}).status_code == 400
assert C.read("rewards.jsonl") == [] and C.read("exclusions.jsonl") == []

# 두 명 빼고 지급: 5명만 받고, 두 명은 '제외 · 사유'로 남는다
r = api.post(URL, json={"exclude": [{"customer_id": a, "reason": "이미 개별 보상함"},
                                    {"customer_id": b, "reason": "기타", "memo": "본인 확인 중"}]}).json()
assert r["issued"] == 5 and r["excluded"] == 2 and r["amount"] == 5 * 3000, r
d = api.get("/console/api/incidents/1001").json()
by = {c["customer_id"]: c for c in d["customers"]}
assert by[a]["status"] == "제외 · 이미 개별 보상함" and not by[a]["rewarded"]
assert by[b]["excluded"]["memo"] == "본인 확인 중" and by[b]["excluded"]["by"] == "규칙(T1)"
assert d["remaining"] == 0 and d["excluded_count"] == 2
assert d["approvals"][-1]["excluded"] == 2 and d["approvals"][-1]["customers"] == 5
assert d["tier"] == "T1"  # 등급은 뺀 고객과 상관없이 전체 대상 기준

# exclude를 안 보내면(예전 화면·스크립트) 이전 제외를 그대로 두고 아무에게도 다시 주지 않는다
r = api.post(URL, json={}).json()
assert r["issued"] == 0 and r["excluded"] == 2, r

# 한 명을 다시 넣으면 그 사람만 지급, 다른 한 명은 계속 제외
r = api.post(URL, json={"exclude": [{"customer_id": b, "reason": "기타", "memo": "본인 확인 중"}]}).json()
assert r["issued"] == 1 and r["amount"] == 3000 and r["excluded"] == 1, r
d = api.get("/console/api/incidents/1001").json()
by = {c["customer_id"]: c for c in d["customers"]}
assert by[a]["rewarded"] and by[a]["excluded"] is None and by[b]["excluded"]
assert [e["action"] for e in C.read("exclusions.jsonl")] == ["exclude", "exclude", "include"]

# 이미 지급한 고객은 뺄 수 없다
assert api.post(URL, json={"exclude": [{"customer_id": a, "reason": "중복 계정"}]}).status_code == 400

# 마지막 한 명도 넣으면 모두 지급
r = api.post(URL, json={"exclude": []}).json()
assert r["issued"] == 1 and r["excluded"] == 0
d = api.get("/console/api/incidents/1001").json()
assert d["remaining"] == 0 and d["excluded_count"] == 0 and sum(c["rewarded"] for c in d["customers"]) == 7
assert len(C.read("rewards.jsonl")) == 7  # 한 사람에게 두 번 주지 않음

# 공개(읽기 전용) 요청은 제외도 못 한다
assert api.post(URL, json={"exclude": []}, headers={"X-Afterbell-Public": "1"}).status_code == 403

page = api.get("/console").text
assert "payLabel" in page and "제외 사유 고르기" in page
print("모두 통과")
