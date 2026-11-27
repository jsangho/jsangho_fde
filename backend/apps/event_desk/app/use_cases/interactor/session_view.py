"""세션 화면 정보: 로그인한 사람의 역할과 주최사 정보, 화면이 쓰는 자원 이름, 대화 횟수, 사용량.
계정 기록과 자원 이름은 호출하는 쪽이 넘기고, 이 함수는 값만 모은다."""


def build_view(sess, rec: dict, role: str, equipment_keys: list, venue_keys: list) -> dict:
    customer = role == "customer"
    return {
        "user_id": sess.user_id,
        "role": role,
        "customer_id": sess.customer_id,
        "approval": rec.get("status") if customer else None,
        "decision_reason": rec.get("decision_reason", "") if customer else "",
        "notices": [n for n in rec.get("notices", []) if not n.get("read")] if customer else [],
        "org_name": rec.get("org_name", "") if customer else "",
        "contact_name": rec.get("contact_name", "") if customer else "",
        "contact_phone": rec.get("contact_phone", "") if customer else "",
        "kind": rec.get("kind", "member") if customer else None,
        "name": rec["name"],
        "equipment": list(equipment_keys),  # 손님 계정은 아직 자원이 없다
        "venues": list(venue_keys),
        "event_turns": len(sess.event_history) // 2,
        "cache_total": sess.cache_total,
    }
