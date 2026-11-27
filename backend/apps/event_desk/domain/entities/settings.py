"""설정과 데모 초기화 규칙: 기본 설정, 부가세율 범위, 초기화 확인 문구.
외부 모듈을 import하지 않는다."""

DEFAULT_SETTINGS = {"vat_percent": 10}
DEMO_CONFIRM = "초기화"


def vat_error(vat_percent: float) -> str | None:
    if not 0 <= vat_percent <= 100:
        return "부가세율은 0에서 100 사이여야 합니다."
    return None


def demo_confirmed(text: str) -> bool:
    return text.strip() == DEMO_CONFIRM
