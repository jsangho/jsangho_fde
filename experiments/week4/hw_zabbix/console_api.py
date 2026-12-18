"""운영자 콘솔 API. 가짜 주문 API(order_api.py)에 붙는다. 화면은 /console.

MCP 도구와 같은 함수(zabbix_mcp, order_mcp)를 그대로 써서, 화면과 Agent가 같은 답을 본다.
지급(POST .../rewards)은 설계서 규칙을 따른다.
- 등급은 요청이 아니라 서버가 policy.json으로 다시 계산한다.
- 같은 주문은 어느 장애에서든 한 번만 보상한다. 같은 장애 안에서는 고객당 한 번.
- T2는 상담원 명단(staff.json)에 있는 상담원이 PIN을 넣어야 승인된다. 틀리면 5번까지, 그 뒤 5분 잠금.
- 승인 뒤 send_hold_sec(기본 5분) 동안은 '발송 대기'이고, 그 사이에는 발송을 멈출 수 있다.
- T3는 화면에서 지급하지 않는다(운영 매니저가 정책부터 정함).
- 시연에서 뺄 장애는 기록 폴더의 hidden_incidents.json(번호 목록)에 적는다.
"""
import hashlib
import hmac
import json
import os
import threading
import time
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

import common as C
import directory
import order_mcp
import zabbix_mcp
from causes import CAUSES, cause_of

HERE = Path(__file__).parent
router = APIRouter()
_issue_lock = threading.Lock()  # 동시에 두 번 눌러도 한 번만 지급


def policy() -> dict:
    return json.loads((HERE / "policy.json").read_text(encoding="utf-8"))


def zc():
    return zabbix_mcp.client()


def _host_id():
    h = zc().call("host.get", {"filter": {"host": [zabbix_mcp.HOST]}, "output": ["hostid"]})
    if not h:
        raise HTTPException(503, f"Zabbix에 호스트 {zabbix_mcp.HOST}가 없습니다. setup_zabbix.py를 먼저 실행하세요.")
    return h[0]["hostid"]


def _canceled() -> set:
    return {c["approval_id"] for c in C.read("cancels.jsonl")}


def _active_rewards() -> list[dict]:
    """발송을 멈추지 않은 지급 기록. 상태(발송 대기, 발송됨)를 지금 시각으로 붙인다."""
    gone, now = _canceled(), time.time()
    out = []
    for r in C.read("rewards.jsonl"):
        if r.get("approval_id") in gone:
            continue
        send_at = r.get("send_at")
        out.append({**r, "status": "발송 대기" if send_at and now < C.parse(send_at).timestamp() else "발송됨"})
    return out


def _rewarded(eventid: str) -> dict:
    return {r["customer_id"]: r for r in _active_rewards() if r["incident_id"] == eventid}


def _rewarded_orders(except_eventid: str) -> dict:
    """다른 장애에서 이미 보상한 주문 → 그 장애 번호."""
    out = {}
    for r in _active_rewards():
        if r["incident_id"] != except_eventid:
            for o in r.get("orders") or [r["order_id"]]:
                out[o] = r["incident_id"]
    return out


EXCLUDE_REASONS = ["이미 개별 보상함", "중복 계정", "부정 사용 의심", "기타"]


def _excluded(eventid: str) -> dict:
    """고객별로 빼고 지급: 고객 → 마지막 제외 기록(다시 넣으면 사라짐). exclusions.jsonl에 action 순서대로 쌓는다."""
    out = {}
    for e in C.read("exclusions.jsonl"):
        if e["incident_id"] != eventid:
            continue
        if e["action"] == "exclude":
            out[e["customer_id"]] = e
        else:
            out.pop(e["customer_id"], None)
    return out


def _hidden() -> set:
    f = C.data_dir() / "hidden_incidents.json"
    return {str(x) for x in json.loads(f.read_text(encoding="utf-8"))} if f.exists() else set()


# 상담원 명단: [{"name", "salt", "pin_hash"}]. add_staff.py로 만든다.
def _staff() -> list[dict]:
    f = C.data_dir() / "staff.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def pin_hash(pin: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 100_000).hex()


_fails: dict = {}  # 상담원 이름 → (틀린 횟수, 잠금 끝 시각)


def check_pin(name: str, pin: str) -> str:
    """맞으면 상담원 이름, 아니면 HTTPException."""
    n, until = _fails.get(name, (0, 0))
    if until > time.time():
        raise HTTPException(429, "PIN을 5번 틀려 5분 동안 잠겼습니다. 잠시 뒤에 다시 하세요.")
    for s in _staff():
        if s["name"] == name and hmac.compare_digest(pin_hash(pin, s["salt"]), s["pin_hash"]):
            _fails.pop(name, None)
            return name
    n += 1
    _fails[name] = (0, time.time() + 300) if n >= 5 else (n, 0)
    raise HTTPException(403, "상담원 이름이나 PIN이 맞지 않습니다.")


def tier_of(customers: int, total: int, p: dict) -> str:
    if customers <= p["t1_max_customers"] and total <= p["t1_max_total"]:
        return "T1"
    if total <= p["t2_max_total"]:
        return "T2"
    return "T3"


CACHE_DIR = "plan_cache"  # 기록 폴더 안. 끝난 장애의 고정 결과(시간대, 피해 주문)를 장애마다 파일 하나로 둔다
SETTLE_SEC = 300          # 복구 5분 뒤면 실패율 기록이 다 들어와 결과가 바뀌지 않는다
SETTLE_FIXED_SEC = 1800   # 고정 보정은 이웃 장애(앞뒤 30분)와 겹친 부분을 잘라 내므로 30분 기다린다


def _now() -> float:
    return time.time()


def _cache_path(eventid: str) -> Path:
    return C.data_dir() / CACHE_DIR / f"{eventid}.json"


def _facts(eventid: str, inc: dict, cause: str) -> dict:
    """끝난 장애의 바뀌지 않는 결과: 실제 시간대, 실패율 기록, 짧은 끊김, 피해 주문(사유별), 주문 표시.

    복구된 지 충분히 지났으면 처음 한 번만 계산해 저장하고 그 뒤로는 파일만 읽는다(만료 없음).
    지급·승인·보류처럼 바뀌는 값은 여기 넣지 않는다.
    """
    f = _cache_path(eventid)
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    w = zabbix_mcp.outage_window_impl(zc(), eventid)
    ws, we = int(C.parse(w["start"]).timestamp()), int(C.parse(w["end"]).timestamp())
    lo, hi = min(ws, inc["clock"]) - 600, max(we, inc["r_clock"]) + 300
    hist = zabbix_mcp.fail_rate_history_impl(zc(), lo, hi, CAUSES[cause]["item"])
    # 실제 장애 구간 바깥의 '실패율 > 0' 구간 = 보상에서 빠진 짧은 끊김
    blips, run = [], None
    for h in hist:
        inside = ws <= h["clock"] <= we
        if h["value"] > 0 and not inside:
            run = run or [h["clock"], h["clock"]]
            run[1] = h["clock"]
        elif run:
            blips.append({"start": run[0] - zabbix_mcp.POLL_SEC, "end": run[1]})
            run = None
    if run:
        blips.append({"start": run[0] - zabbix_mcp.POLL_SEC, "end": run[1]})
    aff = order_mcp.find_affected_impl(w["start"], w["end"], cause=cause)["affected_orders"]
    orders = order_mcp._latest_orders(C.iso(C.parse(w["start"]) - timedelta(hours=2)),
                                      C.iso(C.parse(w["end"]) + timedelta(minutes=1)))
    facts = {"eventid": eventid, "incident": inc, "window": w,
             "history": [{"t": h["clock"], "v": h["value"]} for h in hist], "range": {"from": lo, "to": hi},
             "blips": blips, "affected": aff,
             "details": {a["order_id"]: directory.order_label(orders[a["order_id"]])
                         for a in aff if a["order_id"] in orders}}
    settle = SETTLE_SEC if w["method"] == "history" else SETTLE_FIXED_SEC
    if _now() >= inc["r_clock"] + settle:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps({**facts, "cached_at": C.iso(C.now())}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(f)
    return facts


def _incident(eventid: str) -> dict:
    """Zabbix 장애 정보. 저장된 결과가 있으면 Zabbix에 다시 묻지 않는다(끝난 장애는 바뀌지 않는다)."""
    f = _cache_path(eventid)
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))["incident"]
    return zabbix_mcp.get_incident_impl(zc(), eventid)


def _overlapping(eventid: str, w: dict) -> list[dict]:
    """실제 시간대가 이 장애와 겹치는 다른 장애(숨긴 것 제외)와 그 피해 고객.

    끝난 장애는 저장된 결과에서, 아직 저장 전이면 Zabbix에서 찾아 계산한다(Zabbix가 꺼져 있으면 저장된 것만).
    """
    ws, we = C.parse(w["start"]).timestamp(), C.parse(w["end"]).timestamp()
    hidden, found = _hidden(), {}
    d = C.data_dir() / CACHE_DIR
    for f in (d.glob("*.json") if d.exists() else []):
        found[f.stem] = json.loads(f.read_text(encoding="utf-8"))
    try:
        hid = _host_id()
        ev = zc().call("event.get", {"hostids": [hid], "value": 1, "source": 0, "object": 0,
                                     "time_from": int(ws) - 3600, "time_till": int(we) + 3600,
                                     "output": ["eventid"]})
        for e in ev:
            if e["eventid"] not in found and e["eventid"] != eventid:
                inc = _incident(e["eventid"])
                c = cause_of(inc.get("name", ""))
                if "error" not in inc and inc["resolved"] and c:
                    found[e["eventid"]] = _facts(e["eventid"], inc, c)
    except Exception:  # Zabbix가 꺼져 있어도 저장된 결과로 계산한다
        pass
    p, out = policy(), []
    for eid, fx in found.items():
        if eid == eventid or eid in hidden:
            continue
        os_, oe = C.parse(fx["window"]["start"]).timestamp(), C.parse(fx["window"]["end"]).timestamp()
        if os_ < we and ws < oe:  # 시간대가 겹친다
            c = cause_of(fx["incident"]["name"]) or "payment"
            out.append({"eventid": eid, "label": CAUSES[c]["label"],
                        "coupon": p.get("coupon", {}).get(c, p["coupon_per_customer"]),
                        "customers": {a["customer_id"] for a in fx["affected"]}})
    return out


def _paid_in(eventids: set, customer_id: str) -> int:
    return sum(r["amount"] for r in _active_rewards()
               if r["incident_id"] in eventids and r["customer_id"] == customer_id)


def plan(eventid: str) -> dict:
    """장애 한 건의 보상안: 실제 시간대, 피해 주문, 고객별 묶음, 등급, 지급 현황."""
    inc = _incident(eventid)
    if "error" in inc:
        raise HTTPException(404, inc["error"])
    p = policy()
    known = cause_of(inc["name"])
    cause = known or "payment"  # 사유를 모르는 경보(예: 주문 API 응답 없음)는 결제 피해로 계산한다
    out = {"incident": inc, "policy": p, "cause": known or "other",
           "cause_label": CAUSES[known]["label"] if known else inc["name"],
           "cause_what": CAUSES[cause]["what"], "coupon": p.get("coupon", {}).get(cause, p["coupon_per_customer"])}
    qualifies = inc["severity"] >= p["min_severity"] and (inc["duration_sec"] or 0) >= p["min_duration_sec"]
    out["qualifies"] = qualifies
    if not inc["resolved"]:  # 진행 중인 장애는 기록을 읽지 않는다(복구 뒤에 계산)
        out["state"] = "open"
        return out
    fx = _facts(eventid, inc, cause)
    w = fx["window"]
    out.update(window=w, history=fx["history"], range=fx["range"], blips=fx["blips"])
    st = C.parse(w["start"])
    out["notice"] = {"title": p.get("notice_title", {}).get(cause, "불편을 드려 죄송해요"),
                     "text": p.get("notice", {}).get(cause, "{coupon} 쿠폰을 드렸어요.").format(
                         time=f"{st.hour}시 {st.minute}분", coupon=f"{out['coupon']:,}원",
                         days=p["coupon_valid_days"])}

    # 여기부터는 바뀌는 값: 다른 장애의 지급, 이 장애의 지급·승인·보류 (기록이 작아 매번 읽는다)
    aff = fx["affected"]
    other = _rewarded_orders(eventid)
    elsewhere = [{"order_id": a["order_id"], "customer_id": a["customer_id"],
                  "name": directory.customer(a["customer_id"])["name"], "incident_id": other[a["order_id"]]}
                 for a in aff if a["order_id"] in other]
    by_cust = defaultdict(lambda: {"orders": [], "reasons": set()})
    for a in aff:
        if a["order_id"] in other:  # 다른 장애에서 이미 보상한 주문
            continue
        c = by_cust[a["customer_id"]]
        c["orders"].append(a["order_id"])
        c["reasons"].update(a["reasons"])
    done = _rewarded(eventid)
    ex = _excluded(eventid)
    unit = out["coupon"]
    # 겹침 정책: 실제 시간대가 겹친 장애들에서 같은 고객이 피해를 봤을 때
    #  max_per_customer(기본): 고객당 가장 큰 쿠폰 하나. 이미 받은 겹친 쿠폰만큼 빼고 차액만 준다.
    #  per_incident: 장애마다 따로 준다.
    rule = p.get("overlap_policy", "max_per_customer")
    over = _overlapping(eventid, w)
    customers = []
    for cid, v in sorted(by_cust.items()):
        mine = [o for o in over if cid in o["customers"]]
        paid_other = _paid_in({o["eventid"] for o in mine}, cid) if rule == "max_per_customer" else 0
        amount = done[cid]["amount"] if cid in done else max(0, unit - paid_other)
        customers.append({**directory.customer(cid), "orders": v["orders"],
                          "order_details": [fx["details"][o] for o in v["orders"] if o in fx["details"]],
                          "reasons": sorted(v["reasons"]),
                          "overlaps": [{"eventid": o["eventid"], "label": o["label"], "coupon": o["coupon"],
                                        "paid": _paid_in({o["eventid"]}, cid)} for o in mine],
                          "amount": amount, "full": unit, "covered": cid not in done and amount == 0,
                          "rewarded": cid in done,
                          "excluded": ({k: ex[cid][k] for k in ("reason", "memo", "by", "ts")}
                                       if cid in ex and cid not in done and amount > 0 else None),
                          "status": done[cid]["status"] if cid in done else
                          ("겹친 장애에서 보상됨" if amount == 0 else
                           f"제외 · {ex[cid]['reason']}" if cid in ex else "지급 전"),
                          "rewarded_at": done[cid]["ts"] if cid in done else None})
    total = sum(c["amount"] for c in customers)
    approvals = [a for a in C.read("approvals.jsonl") if a["incident_id"] == eventid]
    gone = _canceled()
    for a in approvals:
        a["state"] = ("멈춤" if a["approval_id"] in gone else
                      "발송 대기" if time.time() < C.parse(a["send_at"]).timestamp() else "발송됨")
    out.update(orders=len(aff) - len(elsewhere), customers=customers, total=total,
               elsewhere=elsewhere, approvals=approvals,
               holds=[h for h in C.read("holds.jsonl") if h["incident_id"] == eventid],
               cached=_cache_path(eventid).exists(),
               overlap_policy=rule, overlapping=[{k: o[k] for k in ("eventid", "label", "coupon")} for o in over],
               overlap_customers=sum(1 for c in customers if c["overlaps"]),
               tier=tier_of(len(customers), unit * len(customers), p),  # 등급은 깎기 전 전체 대상 기준
               remaining=sum(1 for c in customers if not c["rewarded"] and not c["covered"] and not c["excluded"]),
               excluded_count=sum(1 for c in customers if c["excluded"]), exclude_reasons=EXCLUDE_REASONS,
               state="resolved")
    return out


def _public(request: Request) -> bool:
    """공개 주소(afterbell.jsangho.cloud)로 들어온 요청인지. Caddy가 이 머리글을 덮어써서 붙인다.

    서버 안(127.0.0.1:8090, SSH 터널)으로 들어오면 머리글이 없어 운영 화면 그대로다.
    """
    return request.headers.get("x-afterbell-public") == "1"


# 공개 주소 운영팀 로그인(/staff). Caddy가 forward_auth로 이 함수를 불러 비밀번호를 확인한다.
# 비밀번호는 기록 폴더 staff_login.json에 해시로만 둔다(set_staff_login.py). 주소(IP)당 5번 틀리면 5분 잠금.
_login_fails: dict = {}  # 주소 → (틀린 횟수, 잠금 끝 시각)
_login_ok: dict = {}  # Authorization 머리글의 sha256 → 확인한 시각 (매 요청 PBKDF2를 피함, 10분)
LOGIN_MAX, LOGIN_LOCK = 5, 300


def _login_record():
    try:
        return json.loads((C.data_dir() / "staff_login.json").read_text())
    except FileNotFoundError:
        return None


@router.get("/console/auth/staff")
def staff_auth(request: Request):
    from fastapi.responses import Response
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[-1].strip()
    ask = {"WWW-Authenticate": 'Basic realm="Afterbell staff", charset="UTF-8"'}
    n, until = _login_fails.get(ip, (0, 0))
    if until > time.time():
        return Response(f"로그인을 {LOGIN_MAX}번 틀려 {LOGIN_LOCK // 60}분 동안 잠겼어요. 잠시 뒤에 다시 하세요.\n",
                        status_code=429, media_type="text/plain; charset=utf-8",
                        headers={"Retry-After": str(int(until - time.time()) + 1)})
    header = request.headers.get("authorization", "")
    if not header:
        return Response("로그인이 필요해요.\n", status_code=401, headers=ask, media_type="text/plain; charset=utf-8")
    key = hashlib.sha256(header.encode()).hexdigest()
    if _login_ok.get(key, 0) > time.time() - 600:
        _login_fails.pop(ip, None)  # 맞는 로그인은 바로 확인한 경우에도 틀린 횟수를 지운다
        return Response(status_code=200)
    rec, ok = _login_record(), False
    try:
        kind, raw = header.split(" ", 1)
        user, _, pw = __import__("base64").b64decode(raw).decode().partition(":")
        ok = (kind.lower() == "basic" and rec is not None and hmac.compare_digest(user, rec["user"])
              and hmac.compare_digest(pin_hash(pw, rec["salt"]), rec["hash"]))
    except Exception:
        ok = False
    if ok:
        _login_fails.pop(ip, None)
        _login_ok[key] = time.time()
        return Response(status_code=200)
    n += 1
    _login_fails[ip] = (0, time.time() + LOGIN_LOCK) if n >= LOGIN_MAX else (n, 0)
    print(f"staff login fail ip={ip} count={n}", flush=True)
    return Response("아이디나 비밀번호가 맞지 않아요.\n", status_code=401, headers=ask, media_type="text/plain; charset=utf-8")


def no_public(request: Request) -> None:
    """공개 주소에서는 지급·발송 멈추기·보류를 하지 않는다(읽기 전용, Caddy에서도 막는다)."""
    if _public(request):
        raise HTTPException(403, "공개 데모는 읽기 전용이에요. 지급·보류는 운영 화면에서만 할 수 있어요.")


@router.get("/console")
def page():
    return FileResponse(HERE / "console.html", media_type="text/html; charset=utf-8")


@router.get("/console/api/status")
def status(request: Request):
    from order_api import metrics
    try:
        problems = zabbix_mcp.list_problems_impl(zc(), 0)
        zbx = "ok"
    except Exception as e:  # Zabbix가 꺼져 있어도 화면은 열린다
        problems, zbx = [], f"Zabbix에 연결하지 못했습니다: {e}"
    public = _public(request)
    return {"metrics": metrics(), "open_problems": problems, "zabbix": zbx, "now": int(time.time()),
            "staff": [] if public else [s["name"] for s in _staff()], "readonly": public}


@router.get("/console/api/incidents")
def incidents():
    ev = zc().call("event.get", {"hostids": [_host_id()], "value": 1, "source": 0, "object": 0,
                                 "output": ["eventid"], "sortfield": ["clock"], "sortorder": "DESC",
                                 "limit": 20})
    p = policy()
    out, hidden = [], _hidden()
    for e in ev:
        if e["eventid"] in hidden:
            continue
        inc = _incident(e["eventid"])
        if "error" in inc:
            continue
        inc["qualifies"] = inc["severity"] >= p["min_severity"] and (inc["duration_sec"] or 0) >= p["min_duration_sec"]
        inc["rewarded"] = len(_rewarded(inc["eventid"]))
        c = cause_of(inc["name"])
        inc["cause"], inc["cause_label"] = c or "other", CAUSES[c]["label"] if c else inc["name"]
        if inc["resolved"] and inc["qualifies"]:  # 목록에 인원, 금액, 등급, 진행 상태를 같이 보여 준다
            pl = plan(inc["eventid"])
            inc.update(customers=len(pl["customers"]), total=pl["total"], tier=pl["tier"],
                       remaining=pl["remaining"], window=pl["window"],
                       waiting=any(a["state"] == "발송 대기" for a in pl["approvals"]),
                       held=bool(pl["holds"]))
        out.append(inc)
    return out


@router.get("/console/api/incidents/{eventid}")
def incident(eventid: str):
    return plan(eventid)


class Exclude(BaseModel):
    customer_id: str
    reason: str
    memo: str = ""


class Approve(BaseModel):
    approver: str = ""  # T2: 상담원 이름(staff.json)
    pin: str = ""
    # 고객별로 빼고 지급: 이번 승인에서 뺄 고객 전체(사유 필수). 비우면 이전에 뺀 고객도 다시 넣어 모두 지급한다.
    # None(안 보냄)이면 이전 제외를 그대로 둔다(예전 화면·스크립트 호환).
    exclude: list[Exclude] | None = None


@router.post("/console/api/incidents/{eventid}/rewards", dependencies=[Depends(no_public)])
def issue(eventid: str, body: Approve):
    with _issue_lock:
        return _issue(eventid, body)


def _issue(eventid: str, body: Approve):
    pl = plan(eventid)  # 등급은 서버가 다시 계산한다
    if pl.get("state") != "resolved":
        raise HTTPException(409, "복구되지 않은 장애는 보상하지 않습니다. 복구된 뒤에 다시 여세요.")
    if not pl["qualifies"]:
        raise HTTPException(409, "장애 인정 기준(심각도, 지속 시간)에 못 미쳐 보상하지 않습니다.")
    if pl["tier"] == "T3":
        raise HTTPException(403, "T3 건입니다. 운영 매니저가 보상 정책을 정한 뒤에 지급할 수 있습니다.")
    approver = "규칙(T1)"
    if pl["tier"] == "T2":
        if not body.approver.strip() or not body.pin:
            raise HTTPException(400, "T2 건은 상담원 이름과 PIN이 있어야 승인됩니다.")
        approver = check_pin(body.approver.strip(), body.pin)
    eligible = {c["customer_id"]: c for c in pl["customers"] if not c["rewarded"] and c["amount"] > 0}
    before = {cid for cid, c in eligible.items() if c["excluded"]}
    if body.exclude is None:
        want = {cid: None for cid in before}
    else:
        want = {}
        for e in body.exclude:
            if e.customer_id not in eligible:
                raise HTTPException(400, f"뺄 수 없는 고객이에요(대상이 아니거나 이미 지급): {e.customer_id}")
            if e.reason not in EXCLUDE_REASONS:
                raise HTTPException(400, f"제외 사유를 골라 주세요: {', '.join(EXCLUDE_REASONS)}")
            if e.reason == "기타" and not e.memo.strip():
                raise HTTPException(400, "사유가 '기타'면 메모를 적어 주세요.")
            want[e.customer_id] = e
    now = C.now()
    for cid, e in want.items():  # 새로 빼거나 사유를 바꾼 고객
        old = eligible[cid]["excluded"]
        if e is not None and (not old or old["reason"] != e.reason or old["memo"] != e.memo.strip()):
            C.append("exclusions.jsonl", {"incident_id": eventid, "customer_id": cid, "action": "exclude",
                                          "reason": e.reason, "memo": e.memo.strip()[:200], "by": approver,
                                          "ts": C.iso(now)})
    for cid in before - set(want):  # 전에 뺐다가 다시 넣은 고객
        C.append("exclusions.jsonl", {"incident_id": eventid, "customer_id": cid, "action": "include",
                                      "by": approver, "ts": C.iso(now)})
    todo = [c for cid, c in eligible.items() if cid not in want]
    if not todo:
        return {"issued": 0, "skipped": len(pl["customers"]), "excluded": len(want), "tier": pl["tier"],
                "amount": 0, "approval_id": None}
    hold = pl["policy"].get("send_hold_sec", 300)
    send_at = C.iso(now + timedelta(seconds=hold))
    aid = f"AP-{eventid}-{len([a for a in C.read('approvals.jsonl') if a['incident_id'] == eventid]) + 1}"
    for c in todo:
        C.append("rewards.jsonl", {"reward_id": f"RW-{eventid}-{c['customer_id']}", "incident_id": eventid,
                                   "approval_id": aid, "customer_id": c["customer_id"],
                                   "order_id": c["orders"][0], "orders": c["orders"],
                                   "amount": c["amount"], "tier": pl["tier"], "approved_by": approver,
                                   "ts": C.iso(now), "send_at": send_at})
    C.append("approvals.jsonl", {"approval_id": aid, "incident_id": eventid, "tier": pl["tier"],
                                 "approved_by": approver, "customers": len(todo), "excluded": len(want),
                                 "amount": sum(c["amount"] for c in todo), "ts": C.iso(now), "send_at": send_at})
    return {"issued": len(todo), "skipped": len(pl["customers"]) - len(todo), "excluded": len(want), "tier": pl["tier"],
            "amount": sum(c["amount"] for c in todo), "approval_id": aid, "send_at": send_at}


class Hold(BaseModel):
    memo: str = ""


@router.post("/console/api/approvals/{approval_id}/cancel", dependencies=[Depends(no_public)])
def cancel(approval_id: str, body: Hold):
    """발송 대기 중인 승인을 멈춘다. 이미 발송된 것은 멈출 수 없다."""
    with _issue_lock:
        a = next((a for a in C.read("approvals.jsonl") if a["approval_id"] == approval_id), None)
        if not a:
            raise HTTPException(404, "승인 기록이 없습니다.")
        if approval_id in _canceled():
            return {"approval_id": approval_id, "state": "멈춤"}
        if time.time() >= C.parse(a["send_at"]).timestamp():
            raise HTTPException(409, "이미 발송됐습니다. 발송 뒤에는 멈출 수 없습니다.")
        C.append("cancels.jsonl", {"approval_id": approval_id, "ts": C.iso(C.now()), "memo": body.memo.strip()})
        return {"approval_id": approval_id, "state": "멈춤"}


@router.post("/console/api/incidents/{eventid}/hold", dependencies=[Depends(no_public)])
def hold(eventid: str, body: Hold):
    """보류: 지급하지 않고 메모만 남긴다."""
    if not body.memo.strip():
        raise HTTPException(400, "보류 사유를 적어 주세요.")
    C.append("holds.jsonl", {"incident_id": eventid, "memo": body.memo.strip()[:500], "ts": C.iso(C.now())})
    return {"incident_id": eventid, "held": True}


# ---- 총괄 Agent 보고 (2026-12-18): 호스트의 총괄 실행 서버(a2a/lead_server.py)에 맡긴다 ----
# 컨테이너는 호스트의 127.0.0.1에 닿지 않으므로, 도커 네트워크 게이트웨이(호스트) 주소로 부른다.
# 운영 화면에서만 쓴다(공개 주소는 403). 총괄은 읽기와 제안만 하고, 지급·연락·배포는 사람이 한다.
LEAD_PORT = 9010
LEAD_QUESTION = ("장애 {eid}를 정리해줘: 무슨 장애였고, 보상은 어떻게 하고, 고객·가게·라이더에게는 뭐라고 알리고, "
                 "배포 때문인지, 지금 배포해도 되는지.")


def _gateway(table: str | None = None) -> str | None:
    """기본 경로의 게이트웨이(= 도커 네트워크에서 본 호스트). /proc/net/route는 16진수 리틀 엔디언."""
    try:
        table = table if table is not None else Path("/proc/net/route").read_text()
    except OSError:
        return None
    for line in table.splitlines()[1:]:
        f = line.split()
        if len(f) > 2 and f[1] == "00000000" and f[2] != "00000000":
            return ".".join(str(int(f[2][i:i + 2], 16)) for i in (6, 4, 2, 0))
    return None


def lead_url() -> str:
    return os.environ.get("LEAD_URL") or f"http://{_gateway() or '127.0.0.1'}:{LEAD_PORT}"


class LeadAsk(BaseModel):
    question: str = ""


def _lead_call(method: str, path: str, **kw):
    try:
        r = httpx.request(method, lead_url() + path, timeout=10, **kw)
    except httpx.HTTPError as e:
        raise HTTPException(503, f"총괄 Agent 서버에 연결하지 못했어요({lead_url()}). 서버에서 a2a/start.sh로 띄워 주세요: {e}")
    if r.status_code >= 400:
        raise HTTPException(r.status_code, r.json().get("detail", r.text))
    return r.json()


@router.get("/console/api/incidents/{eventid}/lead", dependencies=[Depends(no_public)])
def lead_get(eventid: str):
    """이 장애의 마지막 총괄 보고(실행 중이면 경과 시간)."""
    return _lead_call("GET", f"/runs/{eventid}")


@router.post("/console/api/incidents/{eventid}/lead", dependencies=[Depends(no_public)])
def lead_post(eventid: str, body: LeadAsk):
    """총괄 Agent에게 이 장애를 물어본다(1~2분, 백그라운드). 질문을 비우면 기본 질문."""
    if not eventid.isdigit():
        raise HTTPException(400, "장애 번호가 이상해요.")
    q = body.question.strip()[:500] or LEAD_QUESTION.format(eid=eventid)
    if eventid not in q:
        q = f"(장애 {eventid}) {q}"
    return _lead_call("POST", "/runs", json={"eventid": eventid, "question": q})
