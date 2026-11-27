"""손님 계정 규칙 검사. 외부 모듈을 부르지 않는다.

실행: venv/bin/python it_web/tests/test_accounts_domain.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.domain.entities import accounts as D  # noqa: E402


def test_decision_status_table():
    assert D.DECISION_STATUS == {"approve": "approved", "reject": "rejected", "suspend": "suspended", "resume": "approved"}


def test_reject_needs_reason():  # 리뷰 2
    assert D.needs_reason("reject") is True
    assert D.needs_reason("suspend") is False
    assert D.keeps_reason("reject") and D.keeps_reason("suspend")
    assert not D.keeps_reason("approve") and not D.keeps_reason("resume")


def test_notice_texts_match_current_wording():
    assert D.notice_text("approve", "") == "가입이 승인되었습니다. 이제 제안을 낼 수 있습니다."
    assert D.notice_text("resume", "") == "이용 정지가 풀렸습니다. 다시 제안을 낼 수 있습니다."
    assert D.notice_text("reject", "서류 부족") == "가입이 반려되었습니다. 사유: 서류 부족"
    assert D.notice_text("suspend", "") == "이용이 일시 정지되었습니다."
    assert D.notice_text("suspend", "결제 문제") == "이용이 일시 정지되었습니다. 사유: 결제 문제"


def test_purge_boundary():  # 리뷰 3: 마지막 활동과 가입이 모두 0(1970)일 때
    day = 86400
    assert D.is_idle_guest(0, 0, 180 * day - 1) is False  # 기준 전: 남긴다
    assert D.is_idle_guest(0, 0, 180 * day) is False  # 경계 정확히: 남긴다
    assert D.is_idle_guest(0, 0, 180 * day + 1) is True  # 경계를 1초 넘으면 정리
    assert D.is_idle_guest(180 * day + 5, 0, 180 * day + 1) is False  # 최근 활동이 있으면 남긴다


def test_password_length_boundary():
    assert D.password_too_short("1234567", 8) is True
    assert D.password_too_short("12345678", 8) is False


def test_limits_are_unchanged():
    assert (D.NOTICE_LIMIT, D.GUEST_IDLE_DAYS) == (50, 180)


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
