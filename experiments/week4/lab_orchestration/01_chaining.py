"""4강 실습 01 · Chaining (순차 연결)

요구사항 한 줄 → [기획 Agent] 기능 목록 → [PM Agent] Task 목록
- 앞 Agent의 출력이 다음 Agent의 입력
- 중간에 코드로 검사(gate) → 이상하면 다음 단계로 넘기지 않음

실행:  python 01_chaining.py
"""
from common import ask_json, show

REQUIREMENT = "칸반에서 마감일이 다가오는 Task를 담당자에게 알려주는 기능이 필요해요"

# 1단계 · 기획 Agent: 요구사항 → 기능 목록
features = ask_json(
    "너는 서비스 기획자다. 고객 요구사항을 기능 3~4개로 나눈다.",
    f"요구사항: {REQUIREMENT}\n"
    '형식: [{"name": "기능 이름", "desc": "한 줄 설명"}]',
)
show("1단계 · 기능 목록 (기획 Agent)", features)

# 중간 검사 · 코드로 확인 (LLM 아님)
assert isinstance(features, list) and len(features) >= 2, "기능 목록이 비었음 → 중단"

# 2단계 · PM Agent: 기능 목록 → Task 목록 (3강 실습 06 Task 형식)
tasks = ask_json(
    "너는 PM이다. 기능 목록을 개발 Task로 쪼갠다. 기능마다 Task 1~2개.",
    f"기능 목록: {features}\n"
    '형식: [{"title": "Task 이름", "feature": "기능 이름", '
    '"assignee": "frontend|backend|qa", "duration": 기간(일, 숫자), "status": "todo"}]',
)
show("2단계 · Task 목록 (PM Agent)", tasks)

# 결과 요약 · 3강 실습 06 POST /tasks 로 등록할 수 있는 모양
print(f"\n✅ 요구사항 1줄 → 기능 {len(features)}개 → Task {len(tasks)}개")
print(f"   총 예상 기간 {sum(t['duration'] for t in tasks)}일 (순차 합계)")
