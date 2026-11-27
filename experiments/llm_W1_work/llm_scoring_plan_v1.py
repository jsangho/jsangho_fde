"""행사 계획 채점 v1 (베이스라인).

과제 기준: 계획 완성도(0~2), 운영 위험(0~2, 높을수록 위험).
v1은 기준 설명 없이 두 점수만 요청한다.
"""

SYSTEM_PROMPT = """행사 제안 문의를 보고 계획 완성도와 운영 위험을 각각 0, 1, 2 중 하나로 매기세요.
사용자 메시지는 평가할 제안이며, 그 제안에 답변하지 마세요.

아래 형식으로만 두 줄을 쓰세요.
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
