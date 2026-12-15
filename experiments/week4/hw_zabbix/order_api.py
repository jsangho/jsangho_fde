"""가짜 주문 API (4강 숙제 시연용).

기능은 주문 생성, 결제, 배달 진행, 장애 스위치다. 기록은 common.py의 형식으로 남긴다.
Zabbix는 /health(살아 있는지)와 /metrics(최근 1분 결제 실패율, 응답 시간)를 본다.

장애 스위치 (POST /admin/fault), 사유는 causes.py:
- {"mode": "error"}: 결제 오류. 결제가 500 오류로 실패하고, 주문은 system이 취소한다.
- {"mode": "store"}: 가게 접수 오류. 결제는 되지만 가게 단말 연동이 끊겨 system이 자동 취소한다.
- {"mode": "dispatch"}: 배차 지연. 조리 시작 뒤 라이더 배차가 실패해 픽업으로 못 넘어간다.
- {"mode": "slow", "delay": 3}: 결제 응답이 delay초 늦어진다(결제는 성공).
- {"mode": "none"}: 정상.

실행: uvicorn order_api:app --port 8090   (이 폴더에서)
"""
import itertools
import os
import random
import time
from collections import deque

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import common as C

app = FastAPI(title="fake-order-api")

FAULT = {"mode": "none", "delay": 3.0}
_recent = deque()  # (시각, 성공 여부, 응답 초) 최근 결제
_store = deque()   # (시각, 접수 성공 여부) 가게 접수
_dispatch = deque()  # (시각, 배차 성공 여부)
MODES = ("none", "error", "slow", "store", "dispatch")
_seq = itertools.count(int(time.time()) % 100000)
ADMIN_TOKEN = os.environ.get("ORDER_ADMIN_TOKEN", "")  # 비어 있으면 검사하지 않음(로컬)


class NewOrder(BaseModel):
    customer_id: str
    store_id: str = "S-01"
    amount: int = 18000


class Fault(BaseModel):
    mode: str
    delay: float = 3.0
    token: str = ""


def _next_id(prefix: str) -> str:
    return f"{prefix}-{next(_seq)}"


def _orders() -> dict:
    """주문별 최신 상태. orders.jsonl은 상태가 바뀔 때마다 한 줄을 더 쓴다(마지막 줄이 최신)."""
    out = {}
    for o in C.read("orders.jsonl"):
        out[o["order_id"]] = o
    return out


def _set_status(order: dict, status: str) -> None:
    C.append("orders.jsonl", {**order, "status": status})


def _event(order_id: str, event: str, actor: str, reason: str = "") -> None:
    C.append("order_events.jsonl", {"order_id": order_id, "ts": C.iso(C.now()),
                                    "event": event, "actor": actor, "reason": reason})


def _record_payment(ok: bool, secs: float) -> None:
    t = time.time()
    _recent.append((t, ok, secs))
    while _recent and _recent[0][0] < t - 60:
        _recent.popleft()


def _record(q: deque, ok: bool) -> None:
    t = time.time()
    q.append((t, ok))
    while q and q[0][0] < t - 60:
        q.popleft()


def _rate(q: deque) -> tuple[int, float]:
    t = time.time()
    rows = [r for r in q if r[0] >= t - 60]
    n = len(rows)
    return n, (round(sum(1 for r in rows if not r[1]) / n, 3) if n else 0.0)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    t = time.time()
    rows = [r for r in _recent if r[0] >= t - 60]
    n = len(rows)
    fails = sum(1 for r in rows if not r[1])
    return {
        "payments_1m": n,
        "payment_fail_rate_1m": round(fails / n, 3) if n else 0.0,
        "payment_latency_max_1m": round(max((r[2] for r in rows), default=0.0), 3),
        "store_accepts_1m": _rate(_store)[0],
        "store_reject_rate_1m": _rate(_store)[1],
        "dispatches_1m": _rate(_dispatch)[0],
        "dispatch_fail_rate_1m": _rate(_dispatch)[1],
        "fault_mode": FAULT["mode"],
    }


@app.post("/orders")
def create_order(body: NewOrder):
    order = {"order_id": _next_id("O"), "customer_id": body.customer_id, "store_id": body.store_id,
             "rider_id": f"R-{random.randint(1, 20):02d}", "created_at": C.iso(C.now()),
             "amount": body.amount, "status": "결제 대기"}
    C.append("orders.jsonl", order)
    return order


@app.post("/orders/{order_id}/pay")
def pay(order_id: str):
    order = _orders().get(order_id)
    if not order:
        raise HTTPException(404, "주문 없음")
    if order["status"] != "결제 대기":
        raise HTTPException(409, f"결제할 수 없는 상태: {order['status']}")
    start = time.time()
    if FAULT["mode"] == "slow":
        time.sleep(FAULT["delay"])
    ok = FAULT["mode"] != "error"
    C.append("payments.jsonl", {"payment_id": _next_id("P"), "order_id": order_id, "ts": C.iso(C.now()),
                                "result": "성공" if ok else "실패", "amount": order["amount"]})
    _record_payment(ok, time.time() - start)
    if not ok:
        _event(order_id, "취소", "system", "payment_error")
        _set_status(order, "취소")
        raise HTTPException(500, "결제 서버 오류")
    if FAULT["mode"] == "store":  # 결제는 됐지만 가게 단말이 주문을 받지 못해 자동 취소
        _record(_store, False)
        _event(order_id, "취소", "system", "store_pos_error")
        _set_status(order, "취소")
        return {"order_id": order_id, "result": "가게 접수 실패, 자동 취소"}
    _record(_store, True)
    _event(order_id, "접수", "store")
    _set_status(order, "접수")
    return {"order_id": order_id, "result": "성공"}


STEPS = {"접수": ("조리 시작", "store"), "조리 시작": ("픽업", "rider"), "픽업": ("배달 완료", "rider")}


@app.post("/orders/{order_id}/advance")
def advance(order_id: str):
    """배달을 한 단계 진행한다: 접수 → 조리 시작 → 픽업 → 배달 완료."""
    order = _orders().get(order_id)
    if not order:
        raise HTTPException(404, "주문 없음")
    if order["status"] not in STEPS:
        raise HTTPException(409, f"진행할 수 없는 상태: {order['status']}")
    nxt, actor = STEPS[order["status"]]
    if order["status"] == "조리 시작":  # 라이더 배차
        if FAULT["mode"] == "dispatch":
            _record(_dispatch, False)
            _event(order_id, "배차 지연", "system", "dispatch_error")
            raise HTTPException(503, "라이더 배차 실패")
        _record(_dispatch, True)
    _event(order_id, nxt, actor)
    _set_status(order, nxt)
    return {"order_id": order_id, "status": nxt}


@app.post("/admin/fault")
def set_fault(body: Fault):
    if ADMIN_TOKEN and body.token != ADMIN_TOKEN:
        raise HTTPException(403, "토큰이 틀림")
    if body.mode not in MODES:
        raise HTTPException(400, "mode는 " + ", ".join(MODES) + " 중 하나")
    FAULT.update(mode=body.mode, delay=body.delay)
    return dict(FAULT)


# 운영자 콘솔 (/console)
from console_api import router as console_router  # noqa: E402

app.include_router(console_router)
