"""운영 문서 규칙: 견적 계산, 계약서와 청구서 본문, 회신 문안 입력 글.
외부 모듈을 import하지 않는다. 값만 받고 값만 돌려준다."""

from apps.event_desk.domain.entities.proposals import find_key, parse_equipment_requests, parse_event_date


def compute_quote(ext: dict, status: str, discount_percent_raw, venues: dict, equipment: dict, vat_percent: float) -> dict:
    """견적 초안. 장소 대관료(1일)와 장비 대여료(개당)를 곱해 합친다. 단가가 없는 항목은 금액을 비우고 목록에 적는다.
    venues: 장소 이름 -> {"day_price", "price_is_sample"}. equipment: 장비 이름 -> {"unit_price", "price_is_sample"}."""
    date = parse_event_date(ext.get("일정", ""))
    lines, missing = [], []

    venue_text = ext.get("장소") or "없음"
    venue = find_key(venues, venue_text) if venue_text != "없음" else None
    if venue is None:
        missing.append("장소가 등록되어 있지 않아 대관료를 계산할 수 없습니다.")
    else:
        price = venues[venue].get("day_price")
        lines.append({"구분": "장소", "항목": venue, "내용": f"{date or '날짜 미정'} 대관 1일", "수량": 1, "단가": price, "금액": price,
                      "예시": bool(price is not None and venues[venue].get("price_is_sample"))})
        if price is None:
            missing.append(f"{venue} 대관료 단가가 없습니다.")

    grouped: dict[str, int] = {}
    for r in parse_equipment_requests(ext, list(equipment.keys())):
        if r["name"]:
            grouped[r["name"]] = grouped.get(r["name"], 0) + r["qty"]
        else:
            missing.append(f"'{r['raw']}'은(는) 등록되지 않은 장비라 대여료를 계산할 수 없습니다.")
    for name, qty in grouped.items():
        price = equipment[name].get("unit_price")
        amount = qty * price if price is not None else None
        lines.append({"구분": "장비", "항목": name, "내용": f"{date or '날짜 미정'} 대여", "수량": qty, "단가": price, "금액": amount,
                      "예시": bool(price is not None and equipment[name].get("price_is_sample"))})
        if price is None:
            missing.append(f"{name} 대여료 단가가 없습니다.")

    subtotal = sum(l["금액"] for l in lines if l["금액"] is not None)
    discount_pct = float(discount_percent_raw or 0)
    discount = round(subtotal * discount_pct / 100)
    supply = subtotal - discount                      # 공급가액
    vat_pct = float(vat_percent)
    vat = round(supply * vat_pct / 100)
    return {
        "lines": lines,
        "subtotal": subtotal,
        "discount_percent": discount_pct,
        "discount": discount,
        "supply": supply,
        "vat_percent": vat_pct,
        "vat": vat,
        "total": supply + vat,                        # 합계(부가세 포함)
        "missing": missing,
        "complete": not missing,
        "status": status,
        "sample_price": any(l.get("예시") for l in lines),  # 하나라도 예시 단가가 쓰였으면 표시한다
    }


AMOUNT_KEYS = ("lines", "subtotal", "discount_percent", "discount", "supply", "vat_percent", "vat", "total",
               "missing", "complete", "sample_price")


def contract_body(proposal_id: int, item: dict, quote: dict, customer: dict | None, bookings: list,
                  equipment_bookings: list, vat_percent: float) -> dict:
    ext = item["result"].get("extraction") or {}
    return {
        "proposal_id": proposal_id,
        "customer": {"name": customer["name"], "contact": customer["contact"], "email": customer["email"]} if customer else None,
        "event": {
            "purpose": item["label"],
            "schedule": ext.get("일정") if ext.get("일정") not in (None, "없음") else "",
            "date": (bookings[0]["date"] if bookings else ""),
            "venue": bookings[0]["venue"] if bookings else (ext.get("장소") or ""),
            "people": ext.get("인원") if ext.get("인원") not in (None, "없음") else "",
            "equipment": [{"name": e["name"], "date": e["date"], "qty": e["qty"]} for e in equipment_bookings],
            "message": item["message"][:600],
        },
        "amounts": {k: quote[k] for k in AMOUNT_KEYS},
        "settings": {"vat_percent": vat_percent},
    }


def invoice_body(proposal_id: int, item: dict, quote: dict, customer: dict | None, bookings: list, today) -> dict:
    ext = item["result"].get("extraction") or {}
    return {
        "invoice_no": f"INV-{today:%Y%m%d}-{proposal_id:04d}",
        "issue_date": today.isoformat(),
        "customer": {"name": customer["name"], "contact": customer["contact"], "email": customer["email"]} if customer else None,
        "event": {
            "purpose": item["label"],
            "date": bookings[0]["date"] if bookings else (parse_event_date(ext.get("일정", "")) or ""),
            "venue": bookings[0]["venue"] if bookings else (ext.get("장소") or ""),
        },
        "amounts": {k: quote[k] for k in AMOUNT_KEYS},
    }


def reply_prompt(item: dict, quote: dict, customer: dict | None) -> str:
    """회신 문안 모델에 넣을 입력 글. 제공된 정보만 담는다."""
    ext = item["result"].get("extraction") or {}
    checks = item["result"].get("checks") or []
    lines = [
        f"고객: {customer['name'] if customer else '고객 정보 없음'}",
        f"제안 원문:\n{item['message'][:1200]}",
        f"분류: {item['label']}",
        "추출: " + "; ".join(f"{k} {ext.get(k, '없음')}" for k in ["장소", "일정", "인원", "예산", "장비"]),
    ]
    if checks:
        lines.append("확인 필요 사항: " + " / ".join(f"[{c['구분']} {c['항목']}] {c['내용']}" for c in checks))
    else:
        lines.append("확인 필요 사항: 없음")
    if quote["sample_price"]:
        lines.append("견적: 예시 단가라서 금액을 쓰지 마세요.")
    elif quote["complete"]:
        lines.append(f"견적 합계(부가세 포함): {quote['total']:,}원")
    lines.append(f"제안 상태: {item['status']}")
    return "\n".join(lines)
