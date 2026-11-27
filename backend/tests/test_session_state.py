"""대화 세션 상태 검사: 초기화가 어떤 칸을 비우는지, 분석 결과 기본값. 외부 모듈을 부르지 않는다.

실행: venv/bin/python it_web/tests/test_session_state.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor import session_state as SS  # noqa: E402


class Sess:
    def __init__(self):
        self.event_history = [1]
        self.event_facts = {"a": 1}
        self.last_analysis = {"label": "공연"}


def test_reset_clears_conversation_and_keeps_last_analysis():
    s = Sess()
    SS.reset_conversation(s)
    assert s.event_history == [] and s.event_facts == {}
    assert s.last_analysis == {"label": "공연"}  # 기존 동작: 마지막 분석 결과는 남는다


def test_last_analysis_default_is_empty_dict():
    s = Sess()
    assert SS.last_analysis(s) == {"label": "공연"}
    s.last_analysis = None
    assert SS.last_analysis(s) == {}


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
