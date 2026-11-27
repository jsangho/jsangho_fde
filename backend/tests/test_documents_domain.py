"""운영 문서 규칙 검사(견적 계산, 회신 입력 글). 외부 모듈을 부르지 않는다.

실행: venv/bin/python it_web/tests/test_documents_domain.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.domain.entities import documents as D  # noqa: E402

VENUES = {"대강당": {"day_price": 100, "price_is_sample": True}, "야외 광장": {"day_price": None, "price_is_sample": False}}
EQUIP = {"무선 마이크": {"unit_price": 10, "price_is_sample": False}, "음향 믹서": {"unit_price": None, "price_is_sample": False}}


def test_quote_totals_discount_then_vat_rounding():  # 리뷰 1: 합계 공식
    q = D.compute_quote({"장소": "대강당", "일정": "12월 5일", "장비목록": ["무선 마이크 2개"]}, "접수", 10, VENUES, EQUIP, 10)
    assert q["subtotal"] == 120 and q["discount"] == 12 and q["supply"] == 108 and q["vat"] == 11 and q["total"] == 119
    assert q["sample_price"] is True and q["complete"] is True and q["missing"] == []


def test_quote_missing_items_are_listed_without_amounts():  # 리뷰 1: 단가 없는 항목
    q = D.compute_quote({"장소": "야외 광장", "일정": "12월 1일", "장비목록": ["음향 믹서 1개", "미등록 3개"]},
                        "접수", None, VENUES, EQUIP, 10)
    assert q["complete"] is False
    assert "야외 광장 대관료 단가가 없습니다." in q["missing"]
    assert "음향 믹서 대여료 단가가 없습니다." in q["missing"]
    assert any("등록되지 않은 장비" in m for m in q["missing"])


def test_quote_no_venue_is_missing():
    q = D.compute_quote({"장소": "없음"}, "접수", None, VENUES, EQUIP, 10)
    assert q["missing"][0] == "장소가 등록되어 있지 않아 대관료를 계산할 수 없습니다."


def test_reply_prompt_omits_amount_for_sample_prices():  # 리뷰 2: 예시 단가는 금액을 쓰지 않는다
    item = {"result": {"extraction": {"장소": "대강당"}, "checks": []}, "message": "문의", "label": "공연", "status": "접수"}
    q = {"sample_price": True, "complete": True, "total": 999}
    text = D.reply_prompt(item, q, None)
    assert "예시 단가라서 금액을 쓰지 마세요." in text and "999" not in text


def test_invoice_number_format():
    import datetime
    item = {"result": {"extraction": {}}, "label": "공연", "message": "m", "status": "확정"}
    body = D.invoice_body(7, item, {"lines": [], "subtotal": 0, "discount_percent": 0, "discount": 0, "supply": 0,
                                    "vat_percent": 10, "vat": 0, "total": 0, "missing": [], "complete": True,
                                    "sample_price": False}, None, [], datetime.date(2026, 12, 1))
    assert body["invoice_no"] == "INV-20261201-0007" and body["issue_date"] == "2026-12-01"


def main() -> int:
    fails = 0
    for name, fn in [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]:
        try:
            fn()
            print("통과", name)
        except Exception:
            fails += 1
            print("실패", name)
            traceback.print_exc()
    print("모두 통과" if not fails else f"{fails}건 실패")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
