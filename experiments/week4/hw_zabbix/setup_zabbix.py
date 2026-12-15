"""Zabbix 자동 설정 (컨테이너 안에서 한 번 실행). 여러 번 실행해도 같은 결과가 된다.

1) 기본 관리자 비밀번호(zabbix)를 ZBX_ADMIN_PASSWORD로 바꾼다.
2) 호스트 fake-order-api와 항목을 만든다: /metrics를 10초마다 HTTP로 가져와 실패율·결제 수·응답 시간을 뽑는다.
3) 트리거를 만든다 (설계서 "장애 인정 기준"):
   - 결제 실패율이 2분 내내 50% 초과 → 높음(4). 짧은 끊김은 잡지 않는다.
   - 결제 응답이 2분 내내 2초 초과 → 보통(3)
   - 주문 API가 1분 넘게 응답 없음 → 재해(5)
4) 사유별 경보에 보상 화면 링크를 붙이고, 대시보드 "배달 장애 보상"(실패율 그래프, 결제 수, 장애 기록)을 만든다.
5) MCP용 API 토큰을 만들어 ZABBIX_TOKEN_FILE에 쓴다 (화면에 찍지 않는다).

실행: docker exec hwzbx-order-api python setup_zabbix.py
"""
import os
import sys

import httpx

from causes import CAUSES

URL = os.environ.get("ZABBIX_URL", "http://zabbix-web:8080/api_jsonrpc.php")
NEW_PW = os.environ["ZBX_ADMIN_PASSWORD"]
TOKEN_FILE = os.environ.get("ZABBIX_TOKEN_FILE", "/data/zabbix_token")
HOST = "fake-order-api"
API = "http://order-api:8090"
CONSOLE_URL = os.environ.get("CONSOLE_URL", "http://localhost:8090/console")  # 운영자 PC에서 터널로 여는 주소
_id = 0


def call(method, params, auth=None):
    global _id
    _id += 1
    h = {"Content-Type": "application/json-rpc"}
    if auth:
        h["Authorization"] = f"Bearer {auth}"
    body = httpx.post(URL, headers=h, timeout=30,
                      json={"jsonrpc": "2.0", "method": method, "params": params, "id": _id}).json()
    if "error" in body:
        raise RuntimeError(f"{method}: {body['error'].get('data')}")
    return body["result"]


def login():
    for pw in (NEW_PW, "zabbix"):
        try:
            return call("user.login", {"username": "Admin", "password": pw}), pw
        except RuntimeError:
            pass
    sys.exit("로그인 실패: 관리자 비밀번호를 확인하세요")


sid, used = login()
admin = call("user.get", {"filter": {"username": "Admin"}, "output": ["userid"]}, sid)[0]["userid"]
if used == "zabbix":
    call("user.update", {"userid": admin, "current_passwd": "zabbix", "passwd": NEW_PW}, sid)
    print("관리자 비밀번호를 바꿨다")
    sid, _ = login()

# 기본 호스트 "Zabbix server"는 에이전트가 없어 가짜 장애만 만든다. 끈다(status 1).
for d in call("host.get", {"filter": {"host": ["Zabbix server"], "status": 0}, "output": ["hostid"]}, sid):
    call("host.update", {"hostid": d["hostid"], "status": 1}, sid)

# 호스트 그룹과 호스트
g = call("hostgroup.get", {"filter": {"name": ["Delivery"]}}, sid)
gid = g[0]["groupid"] if g else call("hostgroup.create", {"name": "Delivery"}, sid)["groupids"][0]
h = call("host.get", {"filter": {"host": [HOST]}}, sid)
hid = h[0]["hostid"] if h else call("host.create", {"host": HOST, "groups": [{"groupid": gid}]}, sid)["hostids"][0]


def item(key, **kw):
    got = call("item.get", {"hostids": hid, "filter": {"key_": key}}, sid)
    if got:
        return got[0]["itemid"]
    return call("item.create", {"hostid": hid, "key_": key, **kw}, sid)["itemids"][0]


master = item("order.metrics", name="주문 API 지표(JSON)", type=19, value_type=4, delay="10s",
              url=f"{API}/metrics", history="1d", timeout="5s")
jp = lambda path: [{"type": 12, "params": path, "error_handler": 0, "error_handler_params": ""}]  # noqa: E731
item("payment.fail_rate", name="결제 실패율(최근 1분)", type=18, master_itemid=master, value_type=0,
     preprocessing=jp("$.payment_fail_rate_1m"), history="7d")
item("payment.count", name="결제 수(최근 1분)", type=18, master_itemid=master, value_type=3,
     preprocessing=jp("$.payments_1m"), history="7d")
item("store.reject_rate", name="가게 접수 실패율(최근 1분)", type=18, master_itemid=master, value_type=0,
     preprocessing=jp("$.store_reject_rate_1m"), history="7d")
item("dispatch.fail_rate", name="배차 실패율(최근 1분)", type=18, master_itemid=master, value_type=0,
     preprocessing=jp("$.dispatch_fail_rate_1m"), history="7d")
item("payment.latency_max", name="결제 응답 최대(초, 최근 1분)", type=18, master_itemid=master, value_type=0,
     units="s", preprocessing=jp("$.payment_latency_max_1m"), history="7d")

TRIGGERS = [(c["trigger"], f"min(/{HOST}/{c['item']},2m)>0.5", 4) for c in CAUSES.values()] + [
    ("결제 응답이 2분 넘게 2초를 넘음", f"min(/{HOST}/payment.latency_max,2m)>2", 3),
    ("주문 API 응답 없음(1분)", f"nodata(/{HOST}/order.metrics,1m)=1", 5),
]
CAUSE_TRIGGERS = {c["trigger"] for c in CAUSES.values()}
for desc, expr, prio in TRIGGERS:
    # 사유별 장애 경보에는 보상 화면으로 가는 링크를 붙인다 ({EVENT.ID} = 장애 번호)
    link = {"url": CONSOLE_URL + "#{EVENT.ID}", "url_name": "보상 화면에서 열기"} if desc in CAUSE_TRIGGERS else {}
    old = call("trigger.get", {"hostids": hid, "filter": {"description": [desc]}, "output": ["triggerid"]}, sid)
    if not old:
        call("trigger.create", {"description": desc, "expression": expr, "priority": prio, **link}, sid)
    elif link:
        call("trigger.update", {"triggerid": old[0]["triggerid"], **link}, sid)

# 대시보드: 사유별 실패율 그래프 + 이 호스트의 장애 기록
DASH = "배달 장애 보상"
for d in call("dashboard.get", {"filter": {"name": [DASH]}, "output": ["dashboardid"]}, sid):
    call("dashboard.delete", [d["dashboardid"]], sid)


def graph_ds(i, item_name, color):
    return [{"type": 1, "name": f"ds.{i}.hosts.0", "value": HOST},
            {"type": 1, "name": f"ds.{i}.items.0", "value": item_name},
            {"type": 1, "name": f"ds.{i}.color", "value": color},
            {"type": 0, "name": f"ds.{i}.transparency", "value": 0},
            {"type": 0, "name": f"ds.{i}.fill", "value": 1}]


call("dashboard.create", {"name": DASH, "display_period": 30, "auto_start": 1, "pages": [{"widgets": [
    {"type": "svggraph", "name": "사유별 실패율 (최근 1분, 50%를 2분 넘게 넘으면 장애)", "x": 0, "y": 0,
     "width": 48, "height": 5, "fields":
        graph_ds(0, "결제 실패율(최근 1분)", "C2410C") + graph_ds(1, "가게 접수 실패율(최근 1분)", "534AB7")
        + graph_ds(2, "배차 실패율(최근 1분)", "0F6E56")
        + [{"type": 0, "name": "lefty_min", "value": 0}, {"type": 1, "name": "lefty_max", "value": "1"}]},
    {"type": "item", "name": "최근 1분 결제 수", "x": 48, "y": 0, "width": 24, "height": 5, "fields": [
        {"type": 4, "name": "itemid.0", "value": call("item.get", {"hostids": hid, "filter": {"key_": "payment.count"},
                                                               "output": ["itemid"]}, sid)[0]["itemid"]}]},
    {"type": "problems", "name": "장애 기록 (보상 화면 링크는 장애 이름 메뉴의 '보상 화면에서 열기')", "x": 0, "y": 5,
     "width": 72, "height": 6, "fields": [
        {"type": 0, "name": "show", "value": 2},
        {"type": 3, "name": "hostids.0", "value": hid},
        {"type": 0, "name": "show_lines", "value": 15}]},
]}]}, sid)

# MCP용 API 토큰
if not os.path.exists(TOKEN_FILE):
    old = call("token.get", {"filter": {"name": ["mcp"]}, "output": ["tokenid"]}, sid)
    if old:
        call("token.delete", [t["tokenid"] for t in old], sid)
    tid = call("token.create", {"name": "mcp", "userid": admin}, sid)["tokenids"][0]
    tok = call("token.generate", [tid], sid)[0]["token"]
    fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(tok)
    print("API 토큰을 만들어 파일에 저장했다")

print("설정 끝: 호스트", HOST, "항목 6개, 트리거", len(TRIGGERS), "개, 대시보드", DASH)
