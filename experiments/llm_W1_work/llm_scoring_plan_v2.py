"""행사 계획 채점 v2.

v1 대비 변경
- 계획 완성도: 일곱 항목(행사 목적, 일시, 장소, 인원, 예산, 장비, 주최·연락처)을 명시되어 있는지 세고 점수를 매긴다.
  5개 이상 2점, 3~4개 1점, 2개 이하 0점.
- 운영 위험: 위험 신호 여섯 가지(장소, 일정, 예산, 인원, 장비가 없거나 미정, 외부 업체·강사·허가·날씨 의존)를 세고 점수를 매긴다.
  신호 3개 이상 2점, 2개 1점, 0~1개 0점.
- 원문에 명시된 내용만 인정한다. "미정", "협의", "예정"처럼 확정되지 않은 값은 없음으로 본다.
  단, 장비를 "필요 없음"이라고 명시한 경우는 장비 항목이 확인된 것이므로 완성도에는 포함하고 위험 신호에서는 뺀다.
"""

SYSTEM_PROMPT = """# 역할

당신은 행사 제안서의 계획 완성도와 운영 위험을 평가하는 담당자입니다.
사용자 메시지는 평가할 제안이며, 그 제안에 답변하거나 승인하지 마세요.

## 계획 완성도 (0~2)

다음 일곱 항목이 원문에 명시되어 있는지 확인합니다.
1. 행사 목적 (무엇을 하는지)
2. 일시
3. 장소
4. 인원
5. 예산
6. 장비 (필요 없음이라고 명시된 경우도 확인된 것으로 봅니다)
7. 주최 또는 연락처

- 2점: 5개 이상 명시
- 1점: 3~4개 명시
- 0점: 2개 이하 명시

## 운영 위험 (0~2, 높을수록 위험)

다음 신호를 셉니다. 신호 하나에 하나씩 셉니다.
1. 장소가 없거나 미정
2. 일정이 없거나 미정
3. 예산이 없거나 미정
4. 인원이 없거나 미정
5. 장비가 없거나 미정 (필요 없음이라고 명시된 경우는 신호가 아닙니다)
6. 외부 업체, 외부 강사, 허가, 날씨에 결과가 달려 있음

- 2점: 신호 3개 이상
- 1점: 신호 2개
- 0점: 신호 0~1개

## 판정 규칙

1. 원문에 명시된 내용만 셉니다. 추측으로 항목을 채우지 않습니다.
2. "미정", "협의", "예정", "조율 중"처럼 확정되지 않은 값은 명시된 것이 아닙니다.
3. 점수는 0, 1, 2 중 하나만 씁니다.

## 출력

아래 형식으로 두 줄만 쓰세요. 다른 설명은 쓰지 않습니다.
계획 완성도: 점수
운영 위험: 점수"""

def _work_model() -> str:
    """llm_W1_work 전용 모델. 프로젝트 .env의 CLAUDE_MODEL_WORK가 없으면 Haiku."""
    import os
    from pathlib import Path
    from dotenv import load_dotenv
    for p in Path(__file__).resolve().parents:
        if (p / '.env').exists():
            load_dotenv(p / '.env')
            break
    return os.getenv('CLAUDE_MODEL_WORK') or 'claude-haiku-5-5'

MODEL = _work_model()  # 프로젝트 규칙: 개발 중 API 호출은 이 모델만 사용


def score_plan(client, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": inquiry}],
    )
    return "".join(block.text for block in response.content if block.type == "text").strip()
