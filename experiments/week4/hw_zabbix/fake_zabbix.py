"""로컬 점검용 가짜 Zabbix API. 실제 Zabbix가 없을 때 zabbix-mcp를 확인하려고 쓴다.

event.get, problem.get 두 메서드만 실제 Zabbix 7.0 응답 모양으로 흉내 낸다.
장애 이벤트 1001(복구됨, 복구 이벤트 1002)과 1003(진행 중)을 갖고 있다.
"""
from fastapi import FastAPI, Request

app = FastAPI()

# clock은 초 단위 Unix 시각. 1001: 2026-12-15 18:00:00 ~ 18:12:30 (KST)
EVENTS = {
    "1001": {"eventid": "1001", "name": "결제 실패율이 50%를 넘음", "severity": "4",
             "clock": "1797325200", "r_eventid": "1002", "hosts": [{"host": "fake-order-api"}]},
    "1002": {"eventid": "1002", "name": "결제 실패율이 50%를 넘음", "severity": "4",
             "clock": "1797325950", "r_eventid": "0", "hosts": [{"host": "fake-order-api"}]},
    "1003": {"eventid": "1003", "name": "주문 API 응답 없음", "severity": "5",
             "clock": "1797328800", "r_eventid": "0", "hosts": [{"host": "fake-order-api"}]},
}
# 1004: 복구됐지만 실패율 이력이 없는 장애 (고정 보정으로 돌아가는지 확인용), 2026-12-16 09:00~09:05
EVENTS["1004"] = {"eventid": "1004", "name": "결제 실패율이 50%를 넘음", "severity": "4",
                  "clock": "1797379200", "r_eventid": "1005", "hosts": [{"host": "fake-order-api"}]}
EVENTS["1005"] = {"eventid": "1005", "name": "결제 실패율이 50%를 넘음", "severity": "4",
                  "clock": "1797379500", "r_eventid": "0", "hosts": [{"host": "fake-order-api"}]}
# 1006: 이력으로 구간을 못 찾는 장애(18:16:00~18:17:00). 고정 보정 18:13:00~18:18:00이
# 1001의 실제 시간대(~18:13:30)와 겹쳐서 앞부분이 잘려야 한다.
EVENTS["1006"] = {"eventid": "1006", "name": "결제 실패율이 50%를 넘음", "severity": "4",
                  "clock": "1797326160", "r_eventid": "1007", "hosts": [{"host": "fake-order-api"}]}
EVENTS["1007"] = {"eventid": "1007", "name": "결제 실패율이 50%를 넘음", "severity": "4",
                  "clock": "1797326220", "r_eventid": "0", "hosts": [{"host": "fake-order-api"}]}
OPEN = ["1003"]
MAINT = []  # maintenance.create로 받은 것 (지우면 None)

# 결제 실패율 이력: 17:45~18:20, 10초 간격. 짧은 끊김 17:50:10~17:51:30, 실제 장애 17:57:50~18:13:30
T0 = 1797325200  # 18:00:00


def _rate(c):
    if T0 - 590 <= c <= T0 - 510:
        return 0.4
    if T0 - 130 <= c <= T0 + 810:
        return 0.9
    return 0.0


HISTORY = [{"itemid": "9001", "clock": str(c), "value": str(_rate(c)), "ns": "0"}
           for c in range(T0 - 900, T0 + 1201, 10)]


@app.post("/api_jsonrpc.php")
async def rpc(req: Request):
    body = await req.json()
    m, p = body["method"], body.get("params", {})
    if m == "host.get":
        res = [{"hostid": "10084"}] if "fake-order-api" in p.get("filter", {}).get("host", []) else []
        return {"jsonrpc": "2.0", "result": res, "id": body.get("id")}
    if m == "event.get" and "eventids" not in p:  # 호스트의 문제 이벤트 목록 (복구 이벤트 1002, 1005 제외)
        rows = sorted((EVENTS[i] for i in ("1001", "1003", "1004", "1006")), key=lambda r: r["clock"], reverse=True)
        res = [{"eventid": r["eventid"]} for r in rows]
        return {"jsonrpc": "2.0", "result": res, "id": body.get("id")}
    if m == "event.get":
        rows = [EVENTS[i] for i in p.get("eventids", []) if i in EVENTS]
        res = [{k: v for k, v in r.items() if k in p.get("output", []) or
                (k == "hosts" and "selectHosts" in p) or k == "eventid"} for r in rows]
    elif m == "problem.get":
        sev = {str(s) for s in p.get("severities", range(6))}
        res = [{k: EVENTS[i][k] for k in ("eventid", "name", "severity", "clock")}
               for i in OPEN if EVENTS[i]["severity"] in sev]
    elif m == "maintenance.create":
        MAINT.append(p)
        res = {"maintenanceids": [str(len(MAINT))]}
    elif m == "maintenance.delete":
        res = {"maintenanceids": p}
        for i in p:
            MAINT[int(i) - 1] = None
    elif m == "item.get":
        res = [{"itemid": "9001"}] if p.get("filter", {}).get("key_") == "payment.fail_rate" else []
    elif m == "history.get":
        res = [h for h in HISTORY if p["time_from"] <= int(h["clock"]) <= p["time_till"]]
    else:
        return {"jsonrpc": "2.0", "error": {"code": -32601, "data": f"없는 메서드 {m}"}, "id": body.get("id")}
    return {"jsonrpc": "2.0", "result": res, "id": body.get("id")}
