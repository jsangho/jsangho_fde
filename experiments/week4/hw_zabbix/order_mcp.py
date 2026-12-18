"""order-mcp: 주문 기록 조회 MCP 서버 (읽기 전용).

설계서의 도구 order.get_order, order.get_events, order.find_affected를 제공한다.
find_affected는 장애 시간대의 피해 주문(= 보상 대상 후보)을 뽑는다.

실행(stdio): python order_mcp.py
"""
import json
from datetime import timedelta
from pathlib import Path

from mcp.server.fastmcp import FastMCP

import common as C
from causes import CAUSES

mcp = FastMCP("order-mcp")


def _latest_orders(since: str | None = None, until: str | None = None, order_id: str | None = None) -> dict:
    """주문별 최신 상태. since·until을 주면 그 사이에 만든 주문만 본다(상태 줄도 created_at이 같다).
    order_id를 주면 그 주문 줄만 푼다."""
    out = {}
    for o in C.read("orders.jsonl", since, "created_at", until, f'"{order_id}"' if order_id else None):
        out[o["order_id"]] = o
    return out


@mcp.tool()
def get_order(order_id: str) -> dict:
    """주문 한 건의 최신 상태를 조회한다."""
    o = _latest_orders(order_id=order_id).get(order_id)
    return o or {"error": f"주문 없음: {order_id}"}


@mcp.tool()
def get_events(order_id: str) -> list[dict]:
    """주문 한 건의 상태 이력을 시간순으로 조회한다."""
    rows = [e for e in C.read("order_events.jsonl", contains=f'"{order_id}"') if e["order_id"] == order_id]
    return sorted(rows, key=lambda e: e["ts"])


CANCEL_REASON = {"payment_error": "장애 취소", "store_pos_error": "가게 접수 실패"}


def find_affected_impl(start: str, end: str, before_min: float = 0, after_min: float = 0,
                       delay_min: int = 40, cause: str = "") -> dict:
    s = C.parse(start) - timedelta(minutes=before_min)
    e = C.parse(end) + timedelta(minutes=after_min)
    inside = lambda ts: s <= C.parse(ts) <= e  # noqa: E731
    # 장애 시간대 근처 기록만 푼다: 결제·이벤트는 시작 1분 전부터, 주문은 시작 2시간 전에 만든 것부터
    # 끝도 자른다: 결제·주문은 끝까지, 이벤트는 배달 완료를 보려고 끝 + delay_min + 10분까지 (그 뒤 기록은 풀지 않는다)
    near = C.iso(s - timedelta(minutes=1))
    orders = _latest_orders(C.iso(s - timedelta(hours=2)), C.iso(e + timedelta(minutes=1)))
    hits: dict[str, set] = {}

    for p in C.read("payments.jsonl", near, until=C.iso(e + timedelta(minutes=1))):
        if p["result"] == "실패" and inside(p["ts"]):
            hits.setdefault(p["order_id"], set()).add("결제 실패")
    events = C.read("order_events.jsonl", near, until=C.iso(e + timedelta(minutes=delay_min + 10)))
    for ev in events:
        if not inside(ev["ts"]) or ev["actor"] != "system":
            continue
        if ev["event"] == "취소":
            hits.setdefault(ev["order_id"], set()).add(CANCEL_REASON.get(ev["reason"], "장애 취소"))
        elif ev["event"] == "배차 지연":
            hits.setdefault(ev["order_id"], set()).add("배차 지연")

    # 지연: 장애 시간대에 만든 주문이 delay_min분 넘게 배달 완료되지 않음
    done = {ev["order_id"]: C.parse(ev["ts"]) for ev in events if ev["event"] == "배달 완료"}
    for oid, o in orders.items():
        if o["status"] == "취소" or not inside(o["created_at"]):
            continue
        made = C.parse(o["created_at"])
        finished = done.get(oid)
        limit = made + timedelta(minutes=delay_min)
        if (finished and finished > limit) or (not finished and C.now() > limit):
            hits.setdefault(oid, set()).add("배달 지연")

    if cause in CAUSES:  # 사유가 정해지면 그 사유의 피해만 남긴다
        keep = set(CAUSES[cause]["reasons"])
        hits = {oid: r for oid, r in hits.items() if r & keep}
    affected = [{"order_id": oid, "customer_id": orders.get(oid, {}).get("customer_id"),
                 "amount": orders.get(oid, {}).get("amount"), "reasons": sorted(r)}
                for oid, r in sorted(hits.items())]
    return {"window": {"start": C.iso(s), "end": C.iso(e)},
            "affected_orders": affected,
            "affected_customers": sorted({a["customer_id"] for a in affected if a["customer_id"]}),
            # 합계는 서버가 계산한다(LLM이 더하다 틀리는 일이 있었다, 2026-12-15 A2A 조사)
            "summary": _summary(affected, cause)}


# 겹친 장애 정책(policy.json의 overlap_policy)에 따라 보상액 설명을 바꾼다. 12-16 정책을 per_incident로 바꾼 뒤에도
# '차액 지급' 문장이 남아 장애 조사 Agent가 틀리게 보고했다(12-18).
OVERLAP_NOTE = {
    "per_incident": "겹친 장애 정책은 '장애마다 따로'라 여러 장애에 걸린 고객도 장애마다 쿠폰을 받는다(차액 없음)",
    "max_per_customer": "겹친 장애 정책은 '고객당 가장 큰 쿠폰 하나'라 이미 받은 겹친 쿠폰만큼 빼고 차액만 준다. 이 값은 빼기 전",
}


def _summary(affected: list[dict], cause: str) -> dict:
    """피해 주문 금액(손님이 낸 주문 값)과 보상액(쿠폰)을 따로 계산한다. 둘은 다른 돈이다."""
    n = len({a["customer_id"] for a in affected if a["customer_id"]})
    p = json.loads((Path(__file__).parent / "policy.json").read_text(encoding="utf-8"))
    out = {"orders": len(affected), "customers": n,
           "damaged_order_amount": sum(a["amount"] or 0 for a in affected),
           "damaged_order_amount_note": "피해 주문 금액: 피해 주문들의 주문 값 합계(보상액 아님)"}
    if cause in CAUSES:
        unit = p.get("coupon", {}).get(cause, p["coupon_per_customer"])
        out.update(reward_per_customer=unit, reward_amount=unit * n,
                   reward_note="보상액: 고객당 쿠폰 × 고객 수. " + OVERLAP_NOTE.get(
                       p.get("overlap_policy", "max_per_customer"), "겹친 장애 정책은 보상 화면 기준")
                   + ". 이미 지급·제외한 고객을 빼기 전 값이고, 확정 금액은 보상 화면")
    else:
        out["reward_note"] = "보상액은 사유(cause)를 정해야 계산된다(payment, store, dispatch)"
    return out


@mcp.tool()
def find_affected(start: str, end: str, before_min: float = 0, after_min: float = 0,
                  delay_min: int = 40, cause: str = "") -> dict:
    """장애 시간대의 결제 실패·장애 취소·배달 지연 주문을 뽑는다.

    start, end는 zabbix.get_outage_window가 실패율 이력으로 찾은 실제 장애 시간대(ISO,
    예: 2026-12-15T18:00:00+09:00)를 넘긴다. Zabbix 발생·복구 시각을 그대로 넘기면 판정이 늦은
    만큼 앞쪽 주문이 빠진다. before_min, after_min은 앞뒤에 더 붙일 여유(분)이고 기본은 0이다.
    cause(payment, store, dispatch)를 주면 그 사유의 피해만 뽑는다(zabbix.get_outage_window의 cause).
    보상은 고객 단위라서 affected_customers에 중복 없는 고객 목록도 같이 돌려준다.
    """
    return find_affected_impl(start, end, before_min, after_min, delay_min, cause)


if __name__ == "__main__":
    mcp.run()
