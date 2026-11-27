"""운영 문서 유스케이스 검사. 가짜 포트로 확정 조건, 오류 문구, 회신 문안 처리를 본다.

실행: venv/bin/python it_web/tests/test_documents_app.py
"""

import datetime
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.documents import DocumentError, DocumentService  # noqa: E402


class FakeBook:
    def __init__(self, rows): self.rows = rows
    def get_for_user(self, uid, pid): return self.rows.get(pid)


class FakeLedger:
    def list_bookings(self, uid): return [{"proposal_id": 1, "venue": "야외 광장", "date": "2026-12-01"}]
    def list_equipment_bookings(self, uid): return []


class FakeCatalog:
    def venue_prices(self, uid): return {"야외 광장": {"day_price": 100, "price_is_sample": False}}
    def equipment_prices(self, uid): return {}


class FakeCustomers:
    def get_customer(self, uid, cid): return {"name": "주최사A", "contact": "010-1", "email": "a@x"} if cid == 5 else None


class FakeSettings:
    def vat_setting(self): return 10


class FakeDrafter:
    def __init__(self, text): self.text = text; self.prompts = []
    def draft(self, prompt): self.prompts.append(prompt); return self.text


def make(rows, drafter=None):
    return DocumentService(book=FakeBook(rows), ledger=FakeLedger(), catalog=FakeCatalog(), customers=FakeCustomers(),
                           settings=FakeSettings(), drafter=drafter or FakeDrafter("초안"),
                           quote_xlsx=lambda item, quote: b"x", today=lambda: datetime.date(2026, 12, 1))


def row(status, customer_id=5):
    return {"id": 1, "status": status, "label": "공연", "message": "m", "customer_id": customer_id, "discount_percent": 0,
            "result": {"extraction": {"장소": "야외 광장", "일정": "12월 1일"}, "checks": []}}


def expect(fn, status, detail=None):
    try:
        fn()
    except DocumentError as e:
        assert e.status == status, (e.status, e.detail)
        if detail is not None:
            assert e.detail == detail, e.detail
        return
    raise AssertionError(f"DocumentError({status}) expected")


def test_contract_and_invoice_need_confirmed_status():  # 리뷰 3
    svc = make({1: row("접수")})
    expect(lambda: svc.contract("u", 1), 400, "확정된 제안만 계약서를 만들 수 있습니다. 먼저 제안을 확정해 주세요.")
    expect(lambda: svc.invoice("u", 1), 400, "확정된 제안만 청구서를 만들 수 있습니다. 먼저 제안을 확정해 주세요.")
    expect(lambda: svc.contract("u", 9), 404, "제안을 찾을 수 없습니다.")


def test_confirmed_invoice_uses_today_and_customer():
    body = make({1: row("확정")}).invoice("u", 1)
    assert body["invoice_no"] == "INV-20261201-0001" and body["customer"]["name"] == "주최사A"
    assert body["event"]["date"] == "2026-12-01" and body["event"]["venue"] == "야외 광장"


def test_reply_empty_draft_is_502():  # 리뷰 3
    expect(lambda: make({1: row("접수")}, FakeDrafter("   ")).reply("u", 1), 502,
           "회신 문안을 만들지 못했습니다. 다시 시도해 주세요.")


def test_reply_returns_draft_and_passes_prompt():
    d = FakeDrafter("안녕하세요.")
    assert make({1: row("접수")}, d).reply("u", 1) == {"draft": "안녕하세요."}
    assert d.prompts and "제안 상태: 접수" in d.prompts[0]


def test_quote_for_matches_quote_route_input():
    svc = make({1: row("접수")})
    assert svc.quote("u", 1)["status"] == "접수" and svc.quote("u", 1)["complete"] is True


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
