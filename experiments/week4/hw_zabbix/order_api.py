"""가짜 주문 API (4강 숙제 시연용).

기능은 주문 생성, 결제, 배달 진행, 장애 스위치다. 기록은 common.py의 형식으로 남긴다.
Zabbix는 /health(살아 있는지)와 /metrics(최근 1분 결제 실패율, 응답 시간)를 본다.

장애 스위치 (POST /admin/fault), 사유는 causes.py:
- {"mode": "error"}: 결제 오류. 결제가 500 오류로 실패하고, 주문은 system이 취소한다.
- {"mode": "store"}: 가게 접수 오류. 결제는 되지만 가게 단말 연동이 끊겨 system이 자동 취소한다.
- {"mode": "dispatch"}: 배차 지연. 조리 시작 뒤 라이더 배차가 실패해 픽업으로 못 넘어간다.
- {"mode": "slow", "delay": 3}: 결제 응답이 delay초 늦어진다(결제는 성공).
- {"mode": "none"}: 정상(모두 끔).
범위와 겹침(실제 장애처럼): ratio(0~1)는 결제·배차의 피해 비율(주문 번호로 정해짐),
stores는 가게 접수 오류가 난 가게 목록, add=true면 켜진 다른 장애를 두고 더한다, off=true면 그것만 끈다.

실행: uvicorn order_api:app --port 8090   (이 폴더에서)
"""
import hashlib
import itertools
import json
import os
import random
import re
import threading
import time
from collections import deque

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import common as C

app = FastAPI(title="fake-order-api")

# 켜진 장애들. 여러 개를 동시에 켤 수 있고, 일부만 피해를 보게 범위를 줄 수 있다.
# error: 결제의 ratio만큼 실패(카드사 장애처럼 주문마다 정해짐), store: stores 가게만 접수 실패,
# dispatch: 주문의 ratio만큼 배차 실패(같은 주문은 다시 시도해도 실패), slow: 결제 응답 delay초 지연
FAULTS: dict[str, dict] = {}
_recent = deque()  # (시각, 성공 여부, 응답 초) 최근 결제
_store = deque()   # (시각, 접수 성공 여부) 가게 접수
_dispatch = deque()  # (시각, 배차 성공 여부)
MODES = ("none", "error", "slow", "store", "dispatch")
_ID = re.compile(rb'"(?:order|payment)_id": "[OP]-(\d+)"')


def _start_seq() -> int:
    """다음 주문·결제 번호. 기록(주문·결제)과 정리해 옮긴 기록(id_floor)의 가장 큰 번호 다음부터.

    예전에는 time.time() % 100000에서 시작해 약 28시간마다 번호가 돌아, 다시 시작하면 다른 날 주문과 번호가 겹쳤다
    (12-18 실제 기록에서 444개). 같은 주문은 한 번만 보상하므로 번호가 겹치면 새 주문이 보상에서 빠질 수 있다.
    """
    d, hi = C.data_dir(), 0
    floor = d / "id_floor"
    if floor.exists():
        hi = int(floor.read_text().strip() or 0)
    for name in ("orders.jsonl", "payments.jsonl"):
        f = d / name
        if f.exists():
            with open(f, "rb") as fh:
                for line in fh:
                    for m in _ID.finditer(line):
                        hi = max(hi, int(m.group(1)))
    return hi + 1 if hi else int(time.time()) % 100000


_seq = itertools.count(_start_seq())
ADMIN_TOKEN = os.environ.get("ORDER_ADMIN_TOKEN", "")  # 비어 있으면 검사하지 않음(로컬)


class NewOrder(BaseModel):
    customer_id: str
    store_id: str = "S-01"
    amount: int = 18000


class Fault(BaseModel):
    mode: str
    delay: float = 3.0
    token: str = ""
    ratio: float = 1.0        # error, dispatch: 피해 비율 (0~1)
    stores: list[str] = []    # store: 피해 가게 (비우면 모든 가게)
    add: bool = False         # True면 다른 장애를 그대로 두고 이것만 켠다(시나리오용)
    off: bool = False         # True면 이 장애만 끈다


def _hit(order_id: str, salt: str, ratio: float) -> bool:
    """주문 번호로 정해지는 '피해 여부'. 같은 주문은 늘 같은 답(같은 카드사, 같은 배달 구역)."""
    h = int(hashlib.sha1(f"{salt}:{order_id}".encode()).hexdigest()[:8], 16) % 10000
    return h < ratio * 10000


def fault_mode() -> str:
    return "+".join(sorted(FAULTS)) or "none"


def _next_id(prefix: str) -> str:
    return f"{prefix}-{next(_seq)}"


DONE = ("배달 완료", "취소")  # 끝난 주문: 결제·진행 요청이 오지 않으므로 메모리에 두지 않는다
_idx = {"key": None, "pos": 0, "active": {}}
_idx_lock = threading.Lock()


def _active() -> dict:
    """진행 중 주문(결제 대기~픽업)의 최신 상태. orders.jsonl은 상태가 바뀔 때마다 한 줄을 더 쓴다(마지막 줄이 최신).

    예전에는 요청마다 파일 전체를 풀었다. 주문이 16만 건(28MB)이 되자 결제·진행 요청 하나가 100MB 가까이 써서
    160MB 컨테이너가 메모리 부족으로 계속 죽었다(2026-12-18). 이제 처음 한 번만 끝까지 읽고, 그 뒤에는
    새로 붙은 줄만 읽는다. 파일이 바뀌거나(다른 기록 폴더, reset_demo로 다시 씀) 줄면 처음부터 다시 읽는다.
    """
    f = C.data_dir() / "orders.jsonl"
    with _idx_lock:
        if not f.exists():
            _idx.update(key=None, pos=0, active={})
            return _idx["active"]
        st = f.stat()
        key = (str(f), st.st_ino)
        if _idx["key"] != key or st.st_size < _idx["pos"]:
            _idx.update(key=key, pos=0, active={})
        if st.st_size > _idx["pos"]:
            act = _idx["active"]
            with open(f, "rb") as fh:
                fh.seek(_idx["pos"])
                for raw in fh:
                    if not raw.endswith(b"\n"):  # 쓰는 중인 마지막 줄은 다음에 읽는다
                        break
                    _idx["pos"] += len(raw)
                    if not raw.strip():
                        continue
                    o = json.loads(raw)
                    if o["status"] in DONE:
                        act.pop(o["order_id"], None)
                    else:
                        act[o["order_id"]] = o
        return _idx["active"]


def _find(order_id: str) -> dict | None:
    """주문 한 건의 최신 상태. 진행 중이면 메모리에서, 끝난 주문이면 그 번호 줄만 찾아 푼다."""
    o = _active().get(order_id)
    if o:
        return o
    rows = C.read("orders.jsonl", contains=f'"{order_id}"')
    rows = [r for r in rows if r["order_id"] == order_id]
    return rows[-1] if rows else None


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
        "fault_mode": fault_mode(),
        "faults": FAULTS,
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
    order = _find(order_id)
    if not order:
        raise HTTPException(404, "주문 없음")
    if order["status"] != "결제 대기":
        raise HTTPException(409, f"결제할 수 없는 상태: {order['status']}")
    start = time.time()
    if "slow" in FAULTS:
        time.sleep(FAULTS["slow"]["delay"])
    ok = not ("error" in FAULTS and _hit(order_id, "card", FAULTS["error"]["ratio"]))
    C.append("payments.jsonl", {"payment_id": _next_id("P"), "order_id": order_id, "ts": C.iso(C.now()),
                                "result": "성공" if ok else "실패", "amount": order["amount"]})
    _record_payment(ok, time.time() - start)
    if not ok:
        _event(order_id, "취소", "system", "payment_error")
        _set_status(order, "취소")
        raise HTTPException(500, "결제 서버 오류")
    st = FAULTS.get("store")
    if st and (not st["stores"] or order["store_id"] in st["stores"]):  # 결제는 됐지만 가게 단말이 주문을 못 받아 자동 취소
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
    order = _find(order_id)
    if not order:
        raise HTTPException(404, "주문 없음")
    if order["status"] not in STEPS:
        raise HTTPException(409, f"진행할 수 없는 상태: {order['status']}")
    nxt, actor = STEPS[order["status"]]
    if order["status"] == "조리 시작":  # 라이더 배차
        if "dispatch" in FAULTS and _hit(order_id, "zone", FAULTS["dispatch"]["ratio"]):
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
    if not 0 < body.ratio <= 1:
        raise HTTPException(400, "ratio는 0보다 크고 1 이하")
    if body.mode == "none":
        FAULTS.clear()
    elif body.off:
        FAULTS.pop(body.mode, None)
    else:
        if not body.add:
            FAULTS.clear()
        FAULTS[body.mode] = {"ratio": body.ratio, "stores": body.stores, "delay": body.delay}
    return {"mode": fault_mode(), "faults": FAULTS}


# 운영자 콘솔 (/console)
from console_api import router as console_router  # noqa: E402

app.include_router(console_router)
