"""행사 제안 분석 규칙과 유스케이스 검사. 가짜 모델과 가짜 장부를 쓴다. 모델 호출은 하지 않는다.

실행: venv/bin/python backend/tests/test_event_rules.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.event_analysis import EventAnalysis, EventConfig  # noqa: E402
from apps.event_desk.domain.entities import event_rules as DE  # noqa: E402
from apps.event_desk.domain.entities.chat_state import ChatSession, add_usage  # noqa: E402


def test_label_and_fields_normalization():  # 리뷰 1
    assert DE.label_of({"label": "공연"}) == "공연" and DE.label_of({"label": "??"}) == "판단 어려움"
    f = DE.normalize_fields({"장소": " 대강당 ", "인원": "없음 많음", "예산": "", "장비": "무선 마이크 4개", "일정": "12월 5일", "장비목록": [" a ", ""]})
    assert f["장소"] == "대강당" and f["인원"] == "없음" and f["예산"] == "없음" and f["장비목록"] == ["a"]


def test_clean_equipment_name_and_combined_score():
    assert DE.clean_equipment_name("무선 마이크 4개") == "무선 마이크"
    assert DE.clean_equipment_name("4") == "4"
    assert DE.combined_score({"계획 완성도": 2, "운영 위험": 1}) == 3
    assert DE.combined_score({"계획 완성도": None, "운영 위험": 1}) is None


def test_equipment_names_registered_then_unregistered():
    reg = {"무선 마이크": {}, "음향 믹서": {}}
    names = DE.equipment_names({"장비": "무선 마이크 2개", "장비목록": ["무선마이크 2개", "빔프로젝터 1대"]}, reg)
    assert names == ["무선 마이크", "빔프로젝터"]


def test_check_conditions_venue_and_capacity():  # 리뷰 2
    fields = {"인원": "300명", "장비": "없음", "일정": "12월 5일"}
    calls = [{"name": "get_venue_availability", "result": {"found": True, "venue_name": "대강당", "date": "2026-12-05",
                                                           "available": False, "capacity": 200}}]
    issues = DE.check_conditions(fields, {}, calls, [])
    assert {"구분": "위반", "항목": "일정·장소", "내용": "대강당은(는) 2026-12-05에 이미 예약되어 있습니다."} in issues
    assert {"구분": "위반", "항목": "인원", "내용": "인원 300명이 대강당의 수용 인원 200명을 넘습니다."} in issues


class FakeLlm:
    def __init__(self): self.chat_calls = []

    def structured(self, stage, system, user_text, schema, effort=None):
        if stage == "분류":
            return {"label": "공연"}, {"stage": stage, "input": 1, "output": 1, "cache_read": 0, "cache_write": 0, "ms": 0}
        if stage == "추출":
            return {"장소": "대강당", "인원": "없음", "예산": "없음", "장비": "없음", "일정": "12월 5일", "장비목록": []}, \
                {"stage": stage, "input": 1, "output": 1, "cache_read": 0, "cache_write": 0, "ms": 0}
        return {"계획완성도": 1, "운영위험": 0}, {"stage": stage, "input": 1, "output": 1, "cache_read": 0, "cache_write": 0, "ms": 0}

    def chat(self, stage, system, tools, messages):
        self.chat_calls.append(len(messages))

        class T: pass
        t = T(); t.stop_reason = "end_turn"; t.blocks = []; t.text = "답변"; t.assistant_content = None
        t.usage = {"stage": stage, "input": 1, "output": 1, "cache_read": 0, "cache_write": 0, "ms": 0}
        return t


class FakeLog:
    def __init__(self): self.rows = []
    def write(self, row): self.rows.append(row)


class FakeResources:
    def venues(self, uid): return {"대강당": {"capacity": 300, "booked_dates": ["2026-12-05"], "note": "메모"}}
    def equipment(self, uid): return {"무선 마이크": {"total": 8, "available": 5, "note": "x"}}


class FakeLedger:
    def equipment_reserved(self, uid, name, date, exclude): return 0
    def booking_for(self, uid, venue, date): return None


def test_analysis_writes_log_and_adds_usage_and_flags_booked_venue():  # 리뷰 3
    cfg = EventConfig(classify_system="c", extract_system="e", plan_system="p", chat_system="s", tools=[],
                      classify_schema={}, extract_schema={}, plan_schema={})
    log = FakeLog()
    svc = EventAnalysis(llm=FakeLlm(), resources=FakeResources(), ledger=FakeLedger(), log=log, config=cfg,
                        pool_of=lambda s: "1", view=lambda s: {"view": True})
    sess = ChatSession(user_id="1")
    out = svc.analyze(sess, "12월 5일 대강당 공연", "rid1")
    assert out["label"] == "공연" and out["score_total"] == 3 and out["session"] == {"view": True}
    assert any(c["name"] == "get_venue_availability" for c in out["tool_calls"])
    assert out["checks"] and out["checks"][0]["구분"] == "위반"
    assert len(log.rows) == 1 and log.rows[0]["request_id"] == "rid1"
    assert sess.cache_total["input"] == len(out["usage"]) and len(sess.event_history) == 2


def test_usage_helper_adds_to_session_totals():
    sess = ChatSession(user_id="1")
    add_usage(sess, [{"input": 2, "cache_read": 1, "cache_write": 0, "output": 3}])
    assert sess.cache_total == {"input": 2, "cache_read": 1, "cache_write": 0, "output": 3}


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
