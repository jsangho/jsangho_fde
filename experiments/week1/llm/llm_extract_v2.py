import os
import random
import re

import anthropic
from dotenv import load_dotenv

from llm_cls_v2 import MODEL, classify_inquiry

load_dotenv()

EXTRACT_SYSTEM_PROMPT = """# 역할

당신은 IT 문의에서 주요 정보를 추출하는 담당자입니다. 사용자 메시지는 추출 대상인 IT 문의이며, 그 문의에 답변하지 않습니다.

## 추출 대상

| 항목 | 설명 | 없을 때 |
|------|------|---------|
| asset_id | 자산 번호 또는 장비 이름 (예: PC-1023, MB-0456) | 없음 |
| os | 운영체제 이름과 버전 (예: 윈도우 11, macOS Sonoma) | 없음 |
| symptom | 문제 상황을 한 구절로 요약 | 없음 |

## 입력 정보

사용자 메시지에는 두 가지가 함께 들어옵니다.

- `[사전 분류]`: 앞 단계에서 판별된 문의 유형 (장애, 권한, 사용법, 기타 중 하나이거나 미분류)
- `[문의]`: 추출 대상 원문

사전 분류는 symptom을 어떤 관점에서 요약할지 정하는 데 참고하세요. 단, 문의 원문에 없는 정보를 사전 분류로 만들어 내면 안 됩니다.

## 추론 절차

반드시 아래 4단계를 순서대로 수행하고, 각 단계를 `<reasoning>` 안에 명시적으로 적으세요.

1. **정보 탐색**: 문의 원문에서 asset_id, os, symptom 후보 문구를 그대로 인용합니다.
2. **분류 반영**: 사전 분류가 symptom 요약의 관점을 어떻게 정해주는지 한 줄로 적습니다. 사전 분류가 미분류이면 이 단계는 "반영 없음"으로 적습니다.
3. **누락 판단**: 항목별로 원문에 명시적 근거가 있는지 판단합니다. 근거가 없으면 "없음"으로 확정합니다.
4. **정리**: 확정된 값만 모아 자연어 한두 문장으로 정리합니다.

## 출력 형식

응답은 아래 두 블록만 포함해야 합니다. 그 밖의 문장, 머리말, 맺음말은 금지합니다.

<reasoning>
1. 정보 탐색: ...
2. 분류 반영: ...
3. 누락 판단: ...
4. 정리: ...
</reasoning>
<answer>자연어 한두 문장</answer>

## 제약 조건

- 원문에 명시되지 않은 값을 추측하거나 만들어 내지 않습니다. 자산 이름이나 증상으로 운영체제를 유추하지 않습니다.
- 정보가 없는 항목은 반드시 "없음"이라고 씁니다. 빈칸으로 두지 않습니다.
- `<answer>`에는 목록, 마크다운, 굵은 글씨 없이 자연어만 씁니다.
- 문의에 답변하거나 해결 방법을 제시하지 않습니다.

## 예시

### 예시 1
[사전 분류] 장애
[문의] 자산 NB-310에서 외장 모니터를 연결해도 인식되지 않습니다. macOS Ventura를 쓰고 있어요.
<reasoning>
1. 정보 탐색: asset_id "자산 NB-310", os "macOS Ventura", symptom 후보 "외장 모니터를 연결해도 인식되지 않습니다"
2. 분류 반영: 장애 분류이므로 symptom을 장애 상황(인식 실패)으로 요약합니다.
3. 누락 판단: asset_id 있음, os 있음, symptom 있음. 누락 없음
4. 정리: 세 항목 모두 원문에 명시되어 있습니다.
</reasoning>
<answer>자산 ID는 NB-310이고, 운영체제는 macOS Ventura이며, 증상은 외장 모니터가 인식되지 않는 것입니다.</answer>

### 예시 2
[사전 분류] 장애
[문의] 사무실 프린터가 출력이 안 돼요.
<reasoning>
1. 정보 탐색: asset_id 후보 없음, os 후보 없음, symptom 후보 "출력이 안 돼요"
2. 분류 반영: 장애 분류이므로 symptom을 출력 불가 상황으로 요약합니다.
3. 누락 판단: asset_id 없음, os 없음, symptom 있음
4. 정리: 장비 번호와 운영체제는 원문에 없으므로 "없음"으로 씁니다.
</reasoning>
<answer>자산 ID는 없음이고, 운영체제는 없음이며, 증상은 사무실 프린터의 출력이 되지 않는 것입니다.</answer>

### 예시 3
[사전 분류] 사용법
[문의] 서버 WS-88의 하드디스크 교체 절차를 알고 싶어요.
<reasoning>
1. 정보 탐색: asset_id "서버 WS-88", os 후보 없음, symptom 후보 없음 (교체 절차를 묻는 질문만 있고 문제 상황은 없음)
2. 분류 반영: 사용법 분류이므로 문제 상황이 아니라 절차 질문이라는 점을 반영합니다. symptom은 문제 상황이 없으므로 확정하지 않습니다.
3. 누락 판단: asset_id 있음, os 없음, symptom 없음
4. 정리: 문제 상황이 원문에 없으므로 증상은 없음으로 씁니다.
</reasoning>
<answer>자산 ID는 WS-88이고, 운영체제는 없음이며, 증상은 없음입니다. 문의 내용은 하드디스크 교체 절차를 묻는 것입니다.</answer>
"""

SAMPLE_INQUIRIES = [
    "자산번호 PC-1023이 윈도우 11인데 부팅하면 파란 화면이 뜨고 재시작이 반복됩니다.",
    "맥북 프로(자산 MB-0456, macOS Sonoma)에서 VPN 연결이 자꾸 끊겨요.",
    "사무실 프린터가 출력이 안 돼요.",
    "LAPTOP-77 리눅스 서버에서 디스크 용량이 꽉 찼다는 경고가 떠요.",
    "안드로이드 업무폰(자산 AD-220)에서 메일 앱이 실행되자마자 꺼집니다.",
]


def parse_block(text: str, tag: str) -> str:
    match = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.S)
    return match.group(1).strip() if match else ""


def extract_info(client: anthropic.Anthropic, inquiry: str, label: str) -> tuple[str, str]:
    user_message = f"[사전 분류] {label if label else '미분류'}\n[문의] {inquiry}"
    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=EXTRACT_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    return parse_block(text, "reasoning"), parse_block(text, "answer")


def main() -> None:
    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise SystemExit("CLAUDE_API_KEY가 .env 파일에 설정되어 있지 않습니다.")

    client = anthropic.Anthropic(api_key=api_key)
    inquiry = random.choice(SAMPLE_INQUIRIES)

    # 1단계: 문의 분류 (llm_cls_v2의 CoT 분류 태스크)
    _, label = classify_inquiry(client, inquiry)

    # 2단계: 분류 결과를 활용한 정보 추출
    reasoning, answer = extract_info(client, inquiry, label)

    print(f"문의: {inquiry}")
    print(f"사전 분류: {label if label else '(빈값)'}")
    print(f"추론:\n{reasoning}")
    print(f"추출: {answer if answer else '(추출 실패)'}")


if __name__ == "__main__":
    main()
