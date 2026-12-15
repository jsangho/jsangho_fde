"""4강 실습 04 · Evaluator-Optimizer (작성 · 평가 반복)

[작성 Agent] 초안 → [평가 Agent] 점수 · 피드백 → 기준 미달이면 피드백 반영해 다시 작성
- 통과 기준(PASS_SCORE)에 닿거나 최대 횟수(MAX_ROUNDS)가 되면 멈춤
- 평가 기준을 글로 명확히 줘야 반복이 의미 있음

실행:  python 05_evaluator.py
"""
from common import ask, ask_json, show

TOPIC = "Task 상태 변경 API  PATCH /tasks/:id  (status: todo · doing · review · done)"
PASS_SCORE = 8
MAX_ROUNDS = 3

WRITER = "너는 백엔드 개발자다. API 명세서 항목을 마크다운으로 짧게 쓴다."

CRITERIA = """평가 기준 (각 2점 · 10점 만점)
1. 요청 본문 예시(JSON)가 있다
2. 응답 예시와 상태 코드(200)가 있다
3. 오류 경우(400 · 401 · 403 · 404)가 정리되어 있다
4. 허용되지 않는 상태 값 처리가 적혀 있다
5. 권한(누가 바꿀 수 있는지)이 적혀 있다"""


def write(draft: str | None, feedback: str | None) -> str:
    """작성 Agent · 처음엔 초안, 이후엔 피드백 반영해 수정"""
    if draft is None:
        return ask(WRITER, f"다음 API 명세를 써줘: {TOPIC}")
    return ask(WRITER, f"아래 명세를 피드백대로 고쳐서 전체를 다시 써줘.\n\n[명세]\n{draft}\n\n[피드백]\n{feedback}")


def evaluate(draft: str) -> dict:
    """평가 Agent · 기준표대로 점수와 고칠 점"""
    return ask_json(
        f"너는 엄격한 API 명세 리뷰어다.\n{CRITERIA}",
        f"[명세]\n{draft}\n\n"
        '형식: {"score": 0~10 정수, "feedback": "부족한 기준 번호와 고칠 점, 없으면 빈 문자열"}',
    )


draft, feedback = None, None
for round_no in range(1, MAX_ROUNDS + 1):
    draft = write(draft, feedback)
    result = evaluate(draft)
    score, feedback = result["score"], result["feedback"]

    print(f"\n🔁 {round_no}회차 · 점수 {score}/10 · 길이 {len(draft)}자")
    print(f"   피드백: {feedback or '(없음)'}")

    if score >= PASS_SCORE:
        print(f"✅ 기준 {PASS_SCORE}점 통과 → 종료")
        break
else:
    print(f"⚠️  {MAX_ROUNDS}회 안에 통과 못 함 → 마지막 버전 사용 (사람 검토 필요)")

show("최종 명세", draft)
