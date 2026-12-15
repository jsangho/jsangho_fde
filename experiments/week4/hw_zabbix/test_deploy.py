"""배포 점검 테스트 (가짜 Zabbix, 네트워크·LLM 없음). 실행: python test_deploy.py"""
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
os.environ["ORDER_DATA_DIR"] = tempfile.mkdtemp(prefix="hw_deploy_")

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import common as C  # noqa: E402
import deploy_guard as G  # noqa: E402
import fake_zabbix  # noqa: E402
import zabbix_mcp as Z  # noqa: E402


class _Sync(httpx.BaseTransport):
    def __init__(self, app):
        self.tc = TestClient(app)

    def handle_request(self, request):
        r = self.tc.post(request.url.path, content=request.content, headers=dict(request.headers))
        return httpx.Response(r.status_code, content=r.content, headers=r.headers)


zc = Z.ZabbixClient(url="http://z/api_jsonrpc.php", token="t", transport=_Sync(fake_zabbix.app))
T0 = fake_zabbix.T0

# 장애 1001이 시작되기 직전부터 보면: 새 장애 1001, 열린 장애 1003, 결제 실패율 90% → 판정 나쁨
r = Z.deploy_check_impl(zc, T0 - 60, T0 + 900)
assert not r["ok"]
assert [n["eventid"] for n in r["new_problems"]] == ["1001"], r["new_problems"]
assert r["max_rates"]["payment"]["max"] == 0.9 and r["max_rates"]["store"]["max"] is None
assert any("결제 오류 실패율 최대 90%" in x for x in r["reasons"]) and any("열린 장애" in x for x in r["reasons"])

# 장애가 끝난 뒤 구간: 열린 장애 1003만 남는다
r = Z.deploy_check_impl(zc, T0 + 1000, T0 + 1100)
assert r["new_problems"] == [] and r["max_rates"]["payment"]["max"] == 0.0
assert r["reasons"] == ["열린 장애: 주문 API 응답 없음"]

# 배포 전 확인: 열린 장애가 있거나 장애 시험 중이면 멈춘다
ok, why = G.precheck(zc, fault_mode="store")
assert not ok and any("장애 시험 중" in x for x in why) and any("열린 장애" in x for x in why)
fake_zabbix.OPEN.clear()
ok, why = G.precheck(zc, fault_mode="none")
assert ok and why == [], why

# 유지보수: 만들고 지운다
mid = G.maint_start(10, zc)
m = fake_zabbix.MAINT[int(mid) - 1]
assert m["maintenance_type"] == 0 and m["hosts"] == [{"hostid": "10084"}] and m["timeperiods"][0]["period"] == 660
G.maint_end(mid, zc)
assert fake_zabbix.MAINT[int(mid) - 1] is None

# 배포 뒤 감시: 조용하면 정상, 장애 구간이면 바로 되돌리기 권고, API가 30초 넘게 응답 없으면 권고
ok, r = G.watch(T0 + 1000, 0, zc, sleep=lambda s: None, health=lambda: True, clock=lambda: T0 + 1100)
assert ok, r["reasons"]
ok, r = G.watch(T0 - 60, 999, zc, sleep=lambda s: None, health=lambda: True, clock=lambda: T0 + 900)
assert not ok and any("새 장애 1001번" in x for x in r["reasons"])
calls = []
ok, r = G.watch(T0 + 1000, 999, zc, sleep=lambda s: calls.append(s), health=lambda: False, clock=lambda: T0 + 1100)
assert not ok and "주문 API가 30초 넘게 응답하지 않음" in r["reasons"] and len(calls) == 2

# 명령 출력과 기록
assert G.main([]) == 64
fake_zabbix.OPEN.append("1003")
Z._client = zc
G.API = "http://127.0.0.1:9"  # 주문 API가 없다
assert G.main(["precheck"]) == 1
rows = C.read("deploys.jsonl")
assert rows[-1]["step"] == "precheck" and rows[-1]["ok"] is False
print("모두 통과")
