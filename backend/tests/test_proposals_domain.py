"""운영 제안 규칙 검사. 외부 모듈을 부르지 않는다(PDB 상태 목록과의 일치만 확인한다).

실행: venv/bin/python it_web/tests/test_proposals_domain.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.domain.entities import proposals as DP  # noqa: E402


def test_statuses_match_database_list():
    from apps.event_desk.adapters.outbound.repositories import proposals_db as P
    assert DP.STATUSES == P.STATUSES


def test_parse_event_date_forms():
    assert DP.parse_event_date("12월 5일") == "2026-12-05"
    assert DP.parse_event_date("2027-01-09") == "2027-01-09"
    assert DP.parse_event_date("다음 주") is None
    assert DP.parse_event_date(None) is None


def test_find_key_ignores_spaces_and_partial_match():
    assert DP.find_key(["대강당", "야외 광장"], "야외광장") == "야외 광장"
    assert DP.find_key(["대강당"], "대강당 소") == "대강당"
    assert DP.find_key(["대강당"], "없는장소") is None


def test_confirm_rejections_in_order():  # 리뷰 1: 확정 거절 순서와 메시지
    venues = {"대강당": ["2026-12-05"], "야외 광장": []}
    equip = {"무선 마이크": 5}
    none_reserved = {}
    r = DP.plan_confirmation({"장소": "없음", "일정": "12월 1일"}, "2026-12-01", venues, equip, none_reserved)
    assert (r.status, r.detail) == (400, "장소와 날짜가 있어야 확정할 수 있습니다. 제안 내용을 확인해 주세요.")
    r = DP.plan_confirmation({"장소": "없는장소", "일정": "12월 1일"}, "2026-12-01", venues, equip, none_reserved)
    assert (r.status, r.detail) == (400, "등록되지 않은 장소(없는장소)라서 예약할 수 없습니다.")
    r = DP.plan_confirmation({"장소": "대강당", "일정": "12월 5일"}, "2026-12-05", venues, equip, none_reserved)
    assert (r.status, r.detail) == (409, "대강당 2026-12-05은(는) 기존 예약으로 이미 막혀 있습니다.")
    r = DP.plan_confirmation({"장소": "야외 광장", "일정": "12월 1일", "장비목록": ["무선 마이크 3개"]},
                             "2026-12-01", venues, equip, {"무선 마이크": 3})
    assert (r.status, r.detail) == (409, "무선 마이크 2026-12-01: 필요 3개, 남은 수량 2개라서 확정할 수 없습니다.")


def test_confirm_plan_when_possible():  # 리뷰 1: 가능하면 장소와 장비 수량을 돌려준다
    plan = DP.plan_confirmation({"장소": "야외 광장", "일정": "12월 1일", "장비목록": ["무선 마이크 4개"]},
                                "2026-12-01", {"야외 광장": []}, {"무선 마이크": 5}, {})
    assert isinstance(plan, DP.ConfirmPlan) and plan.venue == "야외 광장" and plan.need == {"무선 마이크": 4}


def test_source_labels():  # 리뷰 2: 출처 이름 규칙
    assert DP.source_label(None, None) == "운영팀 입력"
    assert DP.source_label("G-1", {"kind": "guest"}) == "미가입 손님"
    assert DP.source_label("C-1", {"org_name": "가나"}) == "손님 · 가나"
    assert DP.source_label("C-2", None) == "손님 · 가입 손님"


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
