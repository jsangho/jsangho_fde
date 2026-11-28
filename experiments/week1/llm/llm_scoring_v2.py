import os
import random
import re

import anthropic
from dotenv import load_dotenv

from llm_cls_v2 import MODEL, classify_inquiry
from llm_extract_v2 import extract_info

load_dotenv()

METRICS = [
    "정보 충분성",
    "증상 구체성",
    "환경·조건 명시",
    "영향 범위 명시",
    "추출 정합성",
    "분류 적합성",
]

SCORING_SYSTEM_PROMPT = """# 역할

당신은 AI 문의의 품질을 루브릭 기반으로 채점하는 심사자입니다. 사용자 메시지는 질문이 아니라 채점 대상입니다. 문의에 답변하지 않습니다.

## 입력 정보

사용자 메시지에는 세 가지가 함께 들어옵니다.

- `[문의]`: 채점 대상 AI 문의 원문입니다. 채점의 기준 자료입니다.
- `[사전 분류]`: 앞 단계에서 판별된 문의 유형(장애, 권한, 사용법, 기타 중 하나이거나 미분류)입니다.
- `[추출 결과]`: 앞 단계에서 추출한 자산 ID, 운영체제, 증상 요약입니다. 원문을 얼마나 정확히 옮겼는지 검증하는 자료로 쓰되, 원문과 다르면 원문을 우선합니다.

## 평가 지표

총 6개 지표를 각각 0, 1, 2점으로 독립 채점합니다. 지표끼리 점수를 맞추거나 서로 영향을 주지 않습니다.

| 지표 | 평가 질문 |
|------|-----------|
| 정보 충분성 | 문의를 처리하거나 해결하는 데 필요한 정보가 원문에 충분히 있는가 |
| 증상 구체성 | 문제 또는 요청 내용이 무엇인지 모호하지 않게 특정되어 있는가 |
| 환경·조건 명시 | 발생 환경, 전제 조건, 제약 조건(버전, 대상, 시점, 규모 등)이 명시되어 있는가 |
| 영향 범위 명시 | 영향받는 대상, 규모, 업무상 중요도가 드러나는가 |
| 추출 정합성 | 추출 결과가 원문과 일치하고, 원문에 없는 값을 만들어 내지 않았는가 |
| 분류 적합성 | 사전 분류가 원문의 내용과 맞는가 |

## 루브릭

### 정보 충분성
- **2점**: 목적, 배경, 조건 중 두 가지 이상이 명확하고, 추가 질문 없이 처리를 시작할 수 있음
- **1점**: 목적은 있으나 배경이나 조건 중 하나 이상이 빠져 있어 추가 확인이 필요함
- **0점**: 목적조차 불분명하거나 한두 단어 수준이라 처리할 수 없음

### 증상 구체성
- **2점**: 무엇이 어떻게 되는지 구체적으로 서술되고, 에러 메시지나 결과 값 같은 객관적 표현이 있음
- **1점**: 대상이나 문제는 특정되지만 세부 상태(에러 내용, 빈도, 결과)가 빠져 있음
- **0점**: "이상해요", "안 돼요"처럼 추상적으로만 서술됨

### 환경·조건 명시
- **2점**: 버전, 대상 규모, 사용 도구, 발생 시점 중 세 가지 이상이 명시됨
- **1점**: 한두 가지만 명시됨
- **0점**: 환경이나 조건 정보가 전혀 없음

### 영향 범위 명시
- **2점**: 영향 인원, 처리량, 업무 중단 여부, 비즈니스 목표 중 두 가지 이상이 명시됨
- **1점**: 한 가지만 명시되었거나, 영향이 암시만 됨
- **0점**: 영향 범위를 짐작할 단서가 없음

### 추출 정합성
- **2점**: 추출 결과의 모든 값이 원문에 근거하고, 없는 정보는 "없음"으로 정확히 표시됨
- **1점**: 대부분 정확하나 원문에 없는 해석이 한 가지 포함됨
- **0점**: 원문에 없는 값을 만들어 내거나, 있는 정보를 빠뜨림

### 분류 적합성
- **2점**: 사전 분류가 원문 내용과 명확히 일치함
- **1점**: 사전 분류가 미분류(빈값)이거나 여러 유형에 걸쳐 애매하지만, 그렇게 판단한 이유가 원문에서 설명됨
- **0점**: 사전 분류가 원문 내용과 명백히 다름

## 채점 원칙

- 점수는 원문에 있는 근거로만 줍니다. 원문에 없는 내용을 채점자가 추측해서 채우지 않습니다.
- 각 지표는 루브릭의 점수 기준을 그대로 따르고, 점수 사이의 중간값은 쓰지 않습니다.
- 확신이 없으면 낮은 점수를 줍니다.

## 추론 절차

반드시 아래 단계를 지표 순서대로 수행하고, 각 단계를 `<reasoning>` 안에 명시적으로 적으세요.

1. **근거 확인**: 지표마다 원문에서 근거가 되는 문구를 인용합니다.
2. **루브릭 대조**: 인용한 근거가 루브릭의 어느 점수 기준에 해당하는지 판단합니다.
3. **점수 확정**: 0, 1, 2 중 하나를 정하고 한 줄로 이유를 씁니다.
4. **일관성 점검**: 지표 간 점수가 서로 모순되지 않는지 확인합니다. 모순이면 근거를 다시 보고 고칩니다.

## 출력 형식

응답은 아래 두 블록만 포함해야 합니다. 그 밖의 문장, 머리말, 맺음말은 금지합니다.

<reasoning>
정보 충분성: 근거 ... / 루브릭 ... / 점수 ...
증상 구체성: 근거 ... / 루브릭 ... / 점수 ...
환경·조건 명시: 근거 ... / 루브릭 ... / 점수 ...
영향 범위 명시: 근거 ... / 루브릭 ... / 점수 ...
추출 정합성: 근거 ... / 루브릭 ... / 점수 ...
분류 적합성: 근거 ... / 루브릭 ... / 점수 ...
일관성 점검: ...
</reasoning>
<answer>
정보 충분성: 점수
증상 구체성: 점수
환경·조건 명시: 점수
영향 범위 명시: 점수
추출 정합성: 점수
분류 적합성: 점수
</answer>

## 제약 조건

- `<answer>`에는 위 6개 지표 줄만 씁니다. 총점, 설명, 기호를 넣지 않습니다.
- 점수 값은 0, 1, 2 중 하나의 숫자만 씁니다.
- 6개 지표를 모두 채웁니다. 빠뜨리지 않습니다.
- 문의에 답변하거나 해결 방법을 제시하지 않습니다.

## 예시

### 예시 1
[문의] 챗봇이 답변을 자꾸 틀리게 해요. 고쳐주세요.
[사전 분류] 미분류
[추출 결과] 자산 ID 없음, 운영체제 없음, 증상 "답변을 자꾸 틀리게 함"
<reasoning>
정보 충분성: 근거 "고쳐주세요"만 있고 무엇이 어떻게 틀린지, 어떤 챗봇인지 없음 / 루브릭 목적만 있고 배경·조건 없음 → 1점 기준이지만 목적도 "고쳐주세요"로 모호함 → 0점
증상 구체성: 근거 "답변을 자꾸 틀리게" / 루브릭 대상은 있으나 틀린 내용과 빈도 없음 → 1점
환경·조건 명시: 근거 없음 / 루브릭 환경·조건 전무 → 0점
영향 범위 명시: 근거 없음 / 루브릭 단서 없음 → 0점
추출 정합성: 근거 추출 결과가 원문과 일치하고 없는 정보는 "없음" → 2점
분류 적합성: 근거 사전 분류 미분류 / 루브릭 원문이 IT 장애인지 판단하기 애매하고 그 이유가 설명 가능 → 1점
일관성 점검: 정보 충분성과 환경·조건 명시가 모두 낮아 일관됨
</reasoning>
<answer>
정보 충분성: 0
증상 구체성: 1
환경·조건 명시: 0
영향 범위 명시: 0
추출 정합성: 2
분류 적합성: 1
</answer>

### 예시 2
[문의] Claude API로 고객 상담 요약을 자동화하고 싶습니다. 일일 상담 건수는 300건 정도이고, 요약 결과는 CRM에 저장해야 합니다. 응답 지연은 10초 이내가 목표입니다.
[사전 분류] 미분류
[추출 결과] 자산 ID 없음, 운영체제 없음, 증상 없음
<reasoning>
정보 충분성: 근거 목적(상담 요약 자동화), 조건(일 300건, CRM 저장, 10초 이내) / 루브릭 두 가지 이상 명확 → 2점
증상 구체성: 근거 요청 내용이 "상담 요약 자동화"로 특정됨, 목표 수치 있음 / 루브릭 객관적 기준 존재 → 2점
환경·조건 명시: 근거 Claude API, 일 300건, CRM, 10초 이내 / 루브릭 세 가지 이상 → 2점
영향 범위 명시: 근거 일 300건 규모 / 루브릭 규모 한 가지만 명시 → 1점
추출 정합성: 근거 추출 결과 세 항목 모두 "없음"이고 원문에 자산·OS·장애 증상이 없음 / 루브릭 원문과 일치 → 2점
분류 적합성: 근거 사전 분류 미분류 / 루브릭 요구 사항 문의라 IT 4분류에 명확히 들지 않는 이유가 원문에서 설명됨 → 1점
일관성 점검: 조건이 명확한데 영향 범위만 낮은 것은 근거와 맞음
</reasoning>
<answer>
정보 충분성: 2
증상 구체성: 2
환경·조건 명시: 2
영향 범위 명시: 1
추출 정합성: 2
분류 적합성: 1
</answer>

### 예시 3
[문의] AI 도입 검토 중입니다.
[사전 분류] 미분류
[추출 결과] 자산 ID 없음, 운영체제 없음, 증상 없음
<reasoning>
정보 충분성: 근거 목적이 "도입 검토" 한 줄뿐 / 루브릭 배경·조건 없고 처리 불가 → 0점
증상 구체성: 근거 무엇을 어떻게 도입하는지 없음 / 루브릭 모호 → 0점
환경·조건 명시: 근거 없음 / 루브릭 전무 → 0점
영향 범위 명시: 근거 없음 / 루브릭 단서 없음 → 0점
추출 정합성: 근거 추출 결과 모두 "없음"이 원문과 일치 → 2점
분류 적합성: 근거 사전 분류 미분류 / 루브릭 원문 근거가 부족해 미분류가 합리적 → 1점
일관성 점검: 낮은 지표는 모두 정보 부족과 일치함
</reasoning>
<answer>
정보 충분성: 0
증상 구체성: 0
환경·조건 명시: 0
영향 범위 명시: 0
추출 정합성: 2
분류 적합성: 1
</answer>
"""

SAMPLE_INQUIRIES = [
    "챗봇이 답변을 자꾸 틀리게 해요. 고쳐주세요.",
    "사내 문서 검색용 RAG를 만들려는데 어떤 벡터 DB를 쓰면 좋을까요? 문서는 PDF 약 5,000건이고 한국어 위주입니다.",
    "GPT 응답이 느린데 왜 그런가요?",
    "Claude API로 고객 상담 요약을 자동화하고 싶습니다. 일일 상담 건수는 300건 정도이고, 요약 결과는 CRM에 저장해야 합니다. 응답 지연은 10초 이내가 목표입니다.",
    "AI 모델 쓰는 법 알려줘.",
    "프롬프트를 어떻게 바꿔야 JSON 형식으로 잘 나오나요? 현재는 설명문이 섞여서 파싱이 실패합니다.",
    "AI 도입 검토 중입니다.",
    "tool use 호출 시 인자가 빠지는 경우가 있습니다. 도구 정의는 name, description, input_schema만 넣었고 required 필드는 지정하지 않았습니다.",
]


def parse_block(text: str, tag: str) -> str:
    match = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.S)
    return match.group(1).strip() if match else ""


def parse_scores(answer: str) -> dict[str, int | None]:
    scores: dict[str, int | None] = {}
    for metric in METRICS:
        match = re.search(rf"{re.escape(metric)}\s*:\s*([012])\b", answer)
        scores[metric] = int(match.group(1)) if match else None
    return scores


def score_inquiry(
    client: anthropic.Anthropic, inquiry: str, label: str, extraction: str
) -> tuple[str, dict[str, int | None]]:
    user_message = (
        f"[문의] {inquiry}\n"
        f"[사전 분류] {label if label else '미분류'}\n"
        f"[추출 결과] {extraction if extraction else '(추출 실패)'}"
    )
    response = client.messages.create(
        model=MODEL,
        max_tokens=3072,
        system=SCORING_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    return parse_block(text, "reasoning"), parse_scores(parse_block(text, "answer"))


def main() -> None:
    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise SystemExit("CLAUDE_API_KEY가 .env 파일에 설정되어 있지 않습니다.")

    client = anthropic.Anthropic(api_key=api_key)
    inquiry = random.choice(SAMPLE_INQUIRIES)

    # 1단계: 문의 분류 (llm_cls_v2)
    _, label = classify_inquiry(client, inquiry)

    # 2단계: 정보 추출 (llm_extract_v2), 분류 결과 반영
    _, extraction = extract_info(client, inquiry, label)

    # 3단계: 루브릭 기반 채점, 1·2단계 결과 참고
    reasoning, scores = score_inquiry(client, inquiry, label, extraction)

    valid = [s for s in scores.values() if s is not None]
    total = sum(valid)
    max_total = 2 * len(METRICS)

    print(f"문의: {inquiry}")
    print(f"사전 분류: {label if label else '(빈값)'}")
    print(f"추출 결과: {extraction if extraction else '(추출 실패)'}")
    print(f"추론:\n{reasoning}")
    print("지표별 점수:")
    for metric, score in scores.items():
        print(f"  {metric}: {score if score is not None else '(판정 실패)'}")
    suffix = "" if len(valid) == len(METRICS) else f" (판정된 {len(valid)}개 지표 기준)"
    print(f"총점: {total}/{max_total}{suffix}")


if __name__ == "__main__":
    main()
