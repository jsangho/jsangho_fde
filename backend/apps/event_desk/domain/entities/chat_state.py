"""로그인한 사용자의 대화 상태(행사 제안 대화 기록, 조회 기록, 사용량, 마지막 분석 결과). 외부 모듈을 import하지 않는다."""

import time
from dataclasses import dataclass, field


@dataclass
class ChatSession:
    user_id: str
    event_history: list = field(default_factory=list)  # 행사 제안 대화 원문 (텍스트만)
    event_facts: dict = field(default_factory=dict)  # 행사 제안에서 실제로 한 조회 결과 (조회 기록)
    cache_total: dict = field(default_factory=lambda: {"input": 0, "cache_read": 0, "cache_write": 0, "output": 0})
    last_analysis: dict | None = None  # 마지막 턴의 분석 결과 (분석 페이지용)
    customer_id: str | None = None  # 손님 계정이면 주최사 ID (운영자는 None)
    last_seen: float = field(default_factory=time.time)  # 마지막으로 쓴 시각(세션 만료 계산용)


def add_usage(sess: "ChatSession", usages: list) -> None:
    """이번 요청의 토큰 사용량을 세션의 합계에 더한다."""
    for u in usages:
        for key in ("input", "cache_read", "cache_write", "output"):
            sess.cache_total[key] += u[key]
