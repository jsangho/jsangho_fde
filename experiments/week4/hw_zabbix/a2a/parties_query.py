"""장애로 영향 받은 가게·라이더 조회 (컨테이너 안에서 읽기만, 가게·라이더 연락 Agent가 부른다).

    docker exec -i hwzbx-order-api python - 173 177 < parties_query.py

보상안(console_api.plan, 끝난 장애는 저장된 결과)의 피해 주문을 주문 기록에서 찾아 가게(store_id), 라이더(rider_id),
상태, 배차 지연·픽업·배달 완료 시각을 붙여 JSON 한 줄로 출력한다. 기록은 장애 시간대 근처만 읽는다(메모리 수정 뒤 방식).
"""
import json
import sys
from datetime import timedelta

import common as C
import console_api
import directory
import order_mcp


def parties(eid: str) -> dict:
    try:
        p = console_api.plan(eid)
    except Exception as e:  # 없는 장애(404) 등
        return {"eventid": eid, "error": str(getattr(e, "detail", e))}
    out = {"eventid": eid, "cause": p["cause"], "cause_label": p["cause_label"], "state": p.get("state")}
    if p.get("state") != "resolved":
        return out
    w = p["window"]
    s, e = C.parse(w["start"]), C.parse(w["end"])
    reasons = {}
    for c in p["customers"]:
        for o in c["orders"]:
            reasons[o] = c["reasons"]
    for x in p.get("elsewhere", []):
        reasons.setdefault(x["order_id"], ["다른 장애에서 보상됨"])
    orders = order_mcp._latest_orders(C.iso(s - timedelta(hours=2)), C.iso(e + timedelta(minutes=1)))
    ev = {}
    for r in C.read("order_events.jsonl", C.iso(s - timedelta(minutes=1)), until=C.iso(e + timedelta(minutes=90))):
        if r["order_id"] in reasons:
            ev.setdefault(r["order_id"], {}).setdefault(r["event"], r["ts"])  # 사건마다 처음 시각
    rows = []
    for oid, rs in sorted(reasons.items()):
        o = orders.get(oid, {})
        t = ev.get(oid, {})
        rows.append({"order_id": oid, "store_id": o.get("store_id"), "store": directory.store(o.get("store_id", "")),
                     "rider_id": o.get("rider_id"), "amount": o.get("amount"), "created_at": o.get("created_at"),
                     "status": o.get("status"), "reasons": rs, "dispatch_fail_at": t.get("배차 지연"),
                     "picked_at": t.get("픽업"), "delivered_at": t.get("배달 완료"), "canceled_at": t.get("취소")})
    out.update(window=w, orders=rows)
    return out


if __name__ == "__main__":
    print(json.dumps([parties(x) for x in sys.argv[1:]], ensure_ascii=False))
