"""zabbix-mcp: Zabbix 장애 정보 MCP 서버 (읽기 전용).

설계서의 도구 zabbix.get_incident, zabbix.list_problems를 제공한다.
Zabbix API(JSON-RPC)를 부른다. 주소와 토큰은 환경변수로 받는다.
- ZABBIX_URL: 예) http://127.0.0.1:8081/api_jsonrpc.php
- ZABBIX_TOKEN 또는 ZABBIX_TOKEN_FILE: Zabbix API 토큰 (값은 출력하지 않는다)

실행(stdio): python zabbix_mcp.py
"""
import os
from datetime import datetime

import httpx
from mcp.server.fastmcp import FastMCP

import common as C
from causes import CAUSES, cause_of

mcp = FastMCP("zabbix-mcp")
SEVERITY = {"0": "미분류", "1": "정보", "2": "경고", "3": "보통", "4": "높음", "5": "재해"}


def _env_token() -> str:
    """ZABBIX_TOKEN, 없으면 ZABBIX_TOKEN_FILE 파일에서 읽는다."""
    tok = os.environ.get("ZABBIX_TOKEN", "")
    path = os.environ.get("ZABBIX_TOKEN_FILE", "")
    if not tok and path and os.path.exists(path):
        tok = open(path, encoding="utf-8").read().strip()
    return tok


class ZabbixClient:
    def __init__(self, url: str | None = None, token: str | None = None, transport=None):
        self.url = url or os.environ.get("ZABBIX_URL", "http://127.0.0.1:8081/api_jsonrpc.php")
        self.token = token if token is not None else _env_token()
        self.http = httpx.Client(timeout=10, transport=transport)
        self._id = 0

    def call(self, method: str, params: dict):
        self._id += 1
        headers = {"Content-Type": "application/json-rpc"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        r = self.http.post(self.url, headers=headers,
                           json={"jsonrpc": "2.0", "method": method, "params": params, "id": self._id})
        r.raise_for_status()
        body = r.json()
        if "error" in body:
            raise RuntimeError(f"Zabbix API 오류: {body['error'].get('data') or body['error']}")
        return body["result"]


def _ts(clock) -> str | None:
    c = int(clock or 0)
    return C.iso(datetime.fromtimestamp(c, C.KST)) if c else None


def get_incident_impl(client: ZabbixClient, eventid: str) -> dict:
    ev = client.call("event.get", {"eventids": [str(eventid)],
                                   "output": ["eventid", "name", "severity", "clock", "r_eventid"],
                                   "selectHosts": ["host"]})
    if not ev:
        return {"error": f"장애 없음: {eventid}"}
    ev = ev[0]
    r_clock = None
    if ev.get("r_eventid") and ev["r_eventid"] != "0":
        rec = client.call("event.get", {"eventids": [ev["r_eventid"]], "output": ["clock"]})
        r_clock = rec[0]["clock"] if rec else None
    start, end = int(ev["clock"]), int(r_clock) if r_clock else None
    return {"eventid": ev["eventid"], "name": ev["name"],
            "severity": int(ev["severity"]), "severity_name": SEVERITY.get(str(ev["severity"]), "?"),
            "hosts": [h["host"] for h in ev.get("hosts", [])],
            "clock": start, "r_clock": end,
            "start": _ts(start), "end": _ts(end),
            "resolved": end is not None,
            "duration_sec": (end - start) if end else None}


def list_problems_impl(client: ZabbixClient, min_severity: int = 0) -> list[dict]:
    rows = client.call("problem.get", {"output": ["eventid", "name", "severity", "clock"],
                                       "severities": list(range(min_severity, 6)),
                                       "sortfield": ["eventid"], "sortorder": "DESC"})
    return [{"eventid": p["eventid"], "name": p["name"], "severity": int(p["severity"]),
             "severity_name": SEVERITY.get(str(p["severity"]), "?"), "start": _ts(p["clock"])}
            for p in rows]


HOST = "fake-order-api"
FAIL_KEY = "payment.fail_rate"
POLL_SEC = 10          # 실패율 수집 주기 (setup_zabbix.py의 order.metrics delay)
FIXED_BEFORE, FIXED_AFTER = 180, 60  # 이력이 없을 때만 쓰는 고정 보정 (트리거 2분 + 지표 1분, 뒤 1분)


def fail_rate_history_impl(client: ZabbixClient, time_from: int, time_till: int,
                           key: str = FAIL_KEY) -> list[dict]:
    items = client.call("item.get", {"host": HOST, "filter": {"key_": key}, "output": ["itemid"]})
    if not items:
        return []
    rows = client.call("history.get", {"history": 0, "itemids": [items[0]["itemid"]], "output": "extend",
                                       "time_from": int(time_from), "time_till": int(time_till),
                                       "sortfield": "clock", "sortorder": "ASC"})
    return [{"clock": int(r["clock"]), "ts": _ts(r["clock"]), "value": float(r["value"])} for r in rows]


def _neighbors(client: ZabbixClient, inc: dict, cause: str, span: int = 1800) -> list[dict]:
    """앞뒤 span초 안의 같은 사유 장애 중 이력으로 실제 시간대를 찾은 것."""
    hosts = client.call("host.get", {"filter": {"host": [HOST]}, "output": ["hostid"]})
    if not hosts:
        return []
    ev = client.call("event.get", {"hostids": [hosts[0]["hostid"]], "value": 1, "source": 0, "object": 0,
                                   "time_from": inc["clock"] - span, "time_till": inc["r_clock"] + span,
                                   "output": ["eventid"]})
    out = []
    for e in ev:
        if e["eventid"] == inc["eventid"]:
            continue
        w = outage_window_impl(client, e["eventid"], clip=False)
        if w.get("method") == "history" and w.get("cause") == cause:
            out.append(w)
    return out


def outage_window_impl(client: ZabbixClient, eventid: str, lookback_min: int = 15, clip: bool = True) -> dict:
    """장애 이벤트의 실제 시간대를 실패율 이력에서 거꾸로 찾는다.

    이벤트 발생 시각을 품은, 실패율이 0보다 큰 연속 구간을 찾는다. 앞뒤가 0인 구간으로 끊기므로
    그 바깥의 짧은 끊김은 섞이지 않는다. 시작은 수집 주기만큼 앞당긴다(첫 실패가 다음 수집에 보이므로).
    끝은 0보다 큰 마지막 값의 시각이다(지표가 최근 1분이라 마지막 실패는 그 전에 있다).
    이력이 없거나 구간을 못 찾으면 고정 보정(앞 3분, 뒤 1분)으로 돌아간다.
    """
    inc = get_incident_impl(client, eventid)
    if "error" in inc:
        return inc
    if not inc["resolved"]:
        return {"error": "아직 복구되지 않은 장애다. 복구 뒤에 다시 조회한다.", "incident": inc}
    cause = cause_of(inc["name"]) or "payment"
    key = CAUSES[cause]["item"]
    hist = fail_rate_history_impl(client, inc["clock"] - lookback_min * 60, inc["r_clock"] + 300, key)
    i = max((k for k, h in enumerate(hist) if h["clock"] <= inc["clock"]), default=None)
    if i is not None and hist[i]["value"] > 0:
        a = i
        while a > 0 and hist[a - 1]["value"] > 0:
            a -= 1
        b = i
        while b + 1 < len(hist) and hist[b + 1]["value"] > 0:
            b += 1
        if a > 0 and b + 1 < len(hist):  # 앞뒤 모두 0으로 닫힌 구간만 믿는다
            s, e = hist[a]["clock"] - POLL_SEC, hist[b]["clock"]
            return {"eventid": inc["eventid"], "cause": cause, "cause_label": CAUSES[cause]["label"],
                    "item": key, "method": "history", "start": _ts(s), "end": _ts(e),
                    "samples": b - a + 1, "zabbix_start": inc["start"], "zabbix_end": inc["end"]}
    s, e = inc["clock"] - FIXED_BEFORE, inc["r_clock"] + FIXED_AFTER
    out = {"eventid": inc["eventid"], "cause": cause, "cause_label": CAUSES[cause]["label"],
           "item": key, "method": "fixed", "start": _ts(s), "end": _ts(e),
           "zabbix_start": inc["start"], "zabbix_end": inc["end"],
           "note": "실패율 이력으로 구간을 찾지 못해 고정 보정(앞 3분, 뒤 1분)을 썼다."}
    if clip:  # 고정 보정이 이웃 장애의 실제 시간대와 겹치면 겹친 부분을 잘라낸다
        cut = []
        for w in _neighbors(client, inc, cause):
            ns, ne = int(C.parse(w["start"]).timestamp()), int(C.parse(w["end"]).timestamp())
            if ns < e and ne > s:
                if ns <= inc["clock"] <= ne:  # 이 장애 자체가 이웃 시간대 안: 그쪽에서 보상한다
                    s = e = inc["clock"]
                elif ns > inc["clock"]:
                    e = min(e, ns)
                else:
                    s = max(s, ne)
                cut.append(w["eventid"])
        if cut:
            out.update(start=_ts(s), end=_ts(e), clipped_by=cut,
                       note=out["note"] + " 이웃 장애 " + ", ".join(cut) + "번의 실제 시간대와 겹친 부분은 잘라냈다.")
    return out


DEPLOY_BAD_RATE = 0.2  # 배포 뒤 사유별 실패율이 이 값을 넘으면 되돌리기를 권한다


def deploy_check_impl(client: ZabbixClient, since: int, until: int | None = None) -> dict:
    """배포 판단용: since 이후 새로 생긴 장애, 지금 열린 장애, 사유별 최대 실패율.

    배포 전(since = 지금 - 2분)에는 '지금 배포해도 되나', 배포 뒤(since = 배포 시작)에는
    '배포가 장애를 만들었나'를 본다. 판정은 정상 또는 멈춤(배포 전)/되돌리기 권고(배포 뒤)의 근거가 된다.
    """
    import time as _time
    until = int(until or _time.time())
    open_now = list_problems_impl(client, 0)
    hosts = client.call("host.get", {"filter": {"host": [HOST]}, "output": ["hostid"]})
    new = []
    if hosts:
        ev = client.call("event.get", {"hostids": [hosts[0]["hostid"]], "value": 1, "source": 0, "object": 0,
                                       "time_from": int(since), "output": ["eventid"]})
        for e in ev:
            inc = get_incident_impl(client, e["eventid"])
            if "error" not in inc and since <= inc["clock"] <= until:
                new.append({k: inc[k] for k in ("eventid", "name", "severity_name", "start", "end", "resolved")})
    rates = {}
    for key, c in CAUSES.items():
        h = fail_rate_history_impl(client, since, until, c["item"])
        rates[key] = {"label": c["label"], "max": max((x["value"] for x in h), default=None), "samples": len(h)}
    reasons = [f"열린 장애: {p['name']}" for p in open_now]
    reasons += [f"새 장애 {n['eventid']}번: {n['name']}" for n in new if n["eventid"] not in {p["eventid"] for p in open_now}]
    reasons += [f"{r['label']} 실패율 최대 {r['max']:.0%}" for r in rates.values()
                if r["max"] is not None and r["max"] > DEPLOY_BAD_RATE]
    return {"since": _ts(since), "until": _ts(until), "open_problems": open_now, "new_problems": new,
            "max_rates": rates, "ok": not reasons, "reasons": reasons}


_client = None


def client() -> ZabbixClient:
    global _client
    if _client is None:
        _client = ZabbixClient()
    return _client


@mcp.tool()
def get_incident(eventid: str) -> dict:
    """장애 번호(Zabbix 문제 이벤트 ID)로 발생·복구 시각과 심각도를 조회한다.

    복구 전이면 r_clock, end가 비어 있고 resolved가 false다.
    """
    return get_incident_impl(client(), eventid)


@mcp.tool()
def get_outage_window(eventid: str) -> dict:
    """장애의 사유와 실제 시작·종료 시각을 사유별 실패율 이력으로 거꾸로 찾는다 (보상 대상 시간대).

    사유(cause)는 payment(결제 오류), store(가게 접수 오류), dispatch(배차 지연) 중 하나다.
    Zabbix 발생 시각은 "2분 넘게" 조건 때문에 실제보다 늦다. 그래서 보상 대상을 뽑을 때는
    이 도구의 start, end, cause를 order.find_affected에 그대로 넘긴다. method가 fixed면 이력이 없어
    고정 보정(앞 3분, 뒤 1분)을 쓴 것이다.
    """
    return outage_window_impl(client(), eventid)


@mcp.tool()
def get_fail_rate_history(start: str, end: str, cause: str = "payment") -> list[dict]:
    """사유별 실패율(최근 1분) 이력을 시간순으로 조회한다. start, end는 ISO 시각.
    cause: payment(결제 실패율), store(가게 접수 실패율), dispatch(배차 실패율)."""
    key = CAUSES.get(cause, CAUSES["payment"])["item"]
    return fail_rate_history_impl(client(), int(C.parse(start).timestamp()), int(C.parse(end).timestamp()), key)


@mcp.tool()
def check_deploy(since: str, until: str = "") -> dict:
    """배포 판단: since~until(ISO 시각, until을 비우면 지금) 사이 새 장애, 지금 열린 장애, 사유별(결제·가게 접수·배차) 최대 실패율.

    배포 전에는 since를 2분 전으로 주고 ok가 false면 배포를 멈춘다(장애나 장애 시험 중일 수 있다).
    배포 뒤에는 since를 배포 시작 시각으로 주고 ok가 false면 되돌리기를 권한다. reasons에 근거가 있다.
    지난 배포를 조사할 때는 until을 그 감시가 끝난 시각으로 줘야 뒤에 생긴 장애가 섞이지 않는다.
    """
    return deploy_check_impl(client(), int(C.parse(since).timestamp()),
                             int(C.parse(until).timestamp()) if until else None)


@mcp.tool()
def list_problems(min_severity: int = 0) -> list[dict]:
    """현재 열려 있는(복구되지 않은) 장애 목록을 최신순으로 조회한다. min_severity는 0~5."""
    return list_problems_impl(client(), min_severity)


if __name__ == "__main__":
    mcp.run()
