"""자원 규칙 검사(장소와 장비 입력, 예시 단가 표시). 외부 모듈을 부르지 않는다.

실행: venv/bin/python it_web/tests/test_resources_domain.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.domain.entities import resources as DR  # noqa: E402


def test_venue_error_order_and_messages():  # 리뷰 1: 검사 순서
    assert DR.venue_error(10, -1, []) == "대관료는 0 이상이어야 합니다."
    assert DR.venue_error(0, -1, []) == "대관료는 0 이상이어야 합니다."  # 대관료가 먼저
    assert DR.venue_error(0, None, []) == "수용 인원은 1명 이상이어야 합니다."
    assert DR.venue_error(1, None, ["2026-13-01", "2026-12-05"]) == "날짜 형식이 맞지 않습니다: 2026-13-01 (예: 2026-12-05)"
    assert DR.venue_error(1, None, [" 2026-12-05 "]) is None
    assert DR.venue_error(1, 0, []) is None


def test_equipment_error_order_and_messages():
    assert DR.equipment_error(5, 1, -5) == "대여료는 0 이상이어야 합니다."
    assert DR.equipment_error(-1, 0, None) == "수량은 0 이상이어야 합니다."
    assert DR.equipment_error(2, 3, None) == "사용 가능 수량은 보유 수량을 넘을 수 없습니다."
    assert DR.equipment_error(3, 3, None) is None


def test_sample_flag_kept_only_when_price_unchanged():  # 리뷰 2
    assert DR.keeps_sample(True, 100, 100) is True
    assert DR.keeps_sample(True, 100, 200) is False
    assert DR.keeps_sample(False, 100, 100) is False
    assert DR.keeps_sample(None, None, None) is False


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
