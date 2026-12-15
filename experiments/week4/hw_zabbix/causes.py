"""장애 사유 목록. Zabbix 트리거, 지표, 피해 판정, 쿠폰 금액을 사유별로 묶는다.

- payment: 결제사 장애로 결제가 실패하고 주문이 취소된다.
- store: 결제는 됐지만 가게 주문 단말 연동이 끊겨 시스템이 자동 취소한다.
- dispatch: 라이더 배차 서버 장애로 조리가 끝나도 라이더가 배정되지 않는다.
"""
CAUSES = {
    "payment": {
        "label": "결제 오류",
        "what": "결제사 장애로 결제가 실패하고 주문이 취소됐어요",
        "trigger": "결제 실패율이 2분 넘게 50%를 넘음",
        "item": "payment.fail_rate", "metric": "payment_fail_rate_1m",
        "reasons": ["결제 실패", "장애 취소"],
    },
    "store": {
        "label": "가게 접수 오류",
        "what": "결제는 됐지만 가게 주문 단말 연동이 끊겨 주문이 자동 취소됐어요",
        "trigger": "가게 접수 실패율이 2분 넘게 50%를 넘음",
        "item": "store.reject_rate", "metric": "store_reject_rate_1m",
        "reasons": ["가게 접수 실패"],
    },
    "dispatch": {
        "label": "배차 지연",
        "what": "음식이 나왔는데 라이더 배차가 되지 않아 배달이 늦어졌어요",
        "trigger": "배차 실패율이 2분 넘게 50%를 넘음",
        "item": "dispatch.fail_rate", "metric": "dispatch_fail_rate_1m",
        "reasons": ["배차 지연"],
    },
}


def cause_of(event_name: str) -> str | None:
    """Zabbix 경보 이름으로 사유를 찾는다."""
    for key, c in CAUSES.items():
        if c["trigger"] == event_name:
            return key
    if "결제 실패율" in event_name:  # 예전 이름(가짜 Zabbix 등)
        return "payment"
    return None
