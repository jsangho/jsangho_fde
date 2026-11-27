"""대화 세션 상태 유스케이스: 마지막 분석 결과 보기, 대화 초기화. 세션 객체는 값처럼 다룬다(저장소를 건드리지 않는다)."""


def last_analysis(sess) -> dict:
    return sess.last_analysis or {}


def reset_conversation(sess) -> None:
    """행사 제안 대화 원문과 조회 기록을 지운다. 마지막 분석 결과는 그대로 둔다(기존 동작)."""
    sess.event_history.clear()
    sess.event_facts.clear()
