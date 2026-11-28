import os
import random
import re

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-haiku-5-5"
VALID_LABELS = {"장애", "권한", "사용법", "기타"}

SYSTEM_PROMPT = """# 역할

당신은 IT 헬프데스크의 문의 분류 담당자입니다. 사용자 메시지는 분류할 IT 문의이며, 그 문의에 답변하지 않습니다.

## 분류 기준

| 라벨 | 해당 조건 |
|------|-----------|
| 장애 | 시스템, 서비스, 장비가 동작하지 않거나 오류, 에러, 멈춤, 연결 불가 등 비정상 동작을 보고함 |
| 권한 | 접근 권한, 계정 생성/변경, 승인, 신청 등 권한 및 계정과 직접 관련됨 |
| 사용법 | 기능이 어떻게 동작하는지, 사용 방법을 묻는 질문임 |
| 기타 | 위 3개 라벨 중 어디에도 속하지 않지만 IT 문의 성격은 분명함 |

## 추론 절차

반드시 아래 4단계를 순서대로 수행하고, 각 단계를 `<reasoning>` 안에 명시적으로 적으세요.

1. **근거 추출**: 문의에서 문제 상황, 요청 내용, 키워드를 그대로 인용합니다.
2. **후보 판단**: 분류 기준표에 따라 해당 가능한 라벨 후보를 모두 나열합니다.
3. **근거 검증**: 후보 중 문의의 문장으로 직접 뒷받침되는 라벨을 고릅니다. 근거가 추측에 의존하면 그 후보는 버립니다.
4. **최종 결정**: 근거가 명확하게 하나의 라벨을 가리킬 때만 그 라벨을 선택합니다. 근거가 불명확하면 빈값을 선택합니다.

## 출력 형식

응답은 아래 두 블록만 포함해야 합니다. 그 밖의 문장, 머리말, 맺음말은 금지합니다.

<reasoning>
1. 근거 추출: ...
2. 후보 판단: ...
3. 근거 검증: ...
4. 최종 결정: ...
</reasoning>
<answer>장애 | 권한 | 사용법 | 기타 | (빈값)</answer>

## 제약 조건

- `<answer>` 안에는 위 라벨 4개 중 하나 또는 빈값만 넣습니다. 다른 단어, 설명, 기호를 넣지 않습니다.
- 근거가 명확하지 않으면 반드시 `<answer></answer>`로 빈값을 반환합니다. 추측해서 라벨을 채우지 않습니다.
- 문의 내용에 답변하거나 해결 방법을 제시하지 않습니다.

## 예시

### 예시 1
문의: 결재 상신 버튼을 누르면 화면이 하얗게 멈추고 아무 반응이 없습니다.
<reasoning>
1. 근거 추출: "화면이 하얗게 멈추고", "아무 반응이 없습니다"
2. 후보 판단: 장애 (비정상 동작 보고), 사용법 (해당 없음), 권한 (해당 없음)
3. 근거 검증: 장애 후보가 문장에서 직접 확인됨
4. 최종 결정: 장애
</reasoning>
<answer>장애</answer>

### 예시 2
문의: 보고서 템플릿을 공유 드라이브에 저장하고 싶은데 어떤 메뉴에서 설정하나요?
<reasoning>
1. 근거 추출: "어떤 메뉴에서 설정하나요?"
2. 후보 판단: 사용법 (기능 설정 방법 질문), 권한 (공유 설정이지만 접근 권한 요청은 아님)
3. 근거 검증: 사용법 후보가 질문 형태로 직접 확인됨. 권한 후보는 권한 요청이 아니므로 제외
4. 최종 결정: 사용법
</reasoning>
<answer>사용법</answer>

### 예시 3
문의: 이거 좀 봐주세요. 뭔가 이상한 것 같아요.
<reasoning>
1. 근거 추출: "이거 좀 봐주세요", "뭔가 이상한 것 같아요"
2. 후보 판단: 장애 (이상하다는 표현만 있음), 기타 (대상과 증상이 특정되지 않음)
3. 근거 검증: 어떤 시스템이 어떻게 동작하지 않는지 문장에 없으므로 모든 후보가 추측에 의존함
4. 최종 결정: 근거가 불명확하므로 빈값
</reasoning>
<answer></answer>
"""

SAMPLE_INQUIRIES = [
    "사내 메일 서버에 접속이 안 되고 계속 타임아웃 에러가 납니다.",
    "공유 폴더에 접근하려는데 권한이 없다고 나옵니다. 승인 요청은 어떻게 하나요?",
    "엑셀에서 피벗 테이블을 만드는 방법을 알고 싶어요.",
    "점심 메뉴 추천 시스템 같은 게 있나요?",
    "VPN을 연결했는데 사내 웹사이트가 열리지 않습니다.",
    "신규 입사자 계정을 만들어야 하는데 어느 부서에 요청하면 되나요?",
    "회의실 예약 시스템에서 반복 일정은 어떻게 등록하나요?",
    "오늘 아침부터 결재 시스템이 500 에러를 반환합니다.",
]


def parse_block(text: str, tag: str) -> str:
    match = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.S)
    return match.group(1).strip() if match else ""


def classify_inquiry(client: anthropic.Anthropic, inquiry: str) -> tuple[str, str]:
    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": inquiry}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    reasoning = parse_block(text, "reasoning")
    label = parse_block(text, "answer")
    if label not in VALID_LABELS:
        label = ""
    return reasoning, label


def main() -> None:
    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise SystemExit("CLAUDE_API_KEY가 .env 파일에 설정되어 있지 않습니다.")

    client = anthropic.Anthropic(api_key=api_key)
    inquiry = random.choice(SAMPLE_INQUIRIES)
    reasoning, label = classify_inquiry(client, inquiry)

    print(f"문의: {inquiry}")
    print(f"추론:\n{reasoning}")
    print(f"판별: {label if label else '(빈값)'}")


if __name__ == "__main__":
    main()
