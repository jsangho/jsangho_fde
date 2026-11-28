"""샘플 청크 40개 각각에 자연스러운 사용자 질문 1개를 만든다(claude-haiku-5-5).

- 40개 청크는 무작위로 뽑은 그대로 쓴다. 교체하지 않는다.
- 질문은 고객이 실제로 물을 말투로 쓴다. 조항 번호나 약관 문장을 그대로 옮기지 않는다.
- answerable은 참고용 표시다(조항만으로 답이 가능한지 모델이 본 값). 필터링에는 쓰지 않는다.
- 호출이 실패하면 최대 3번까지 다시 시도한다. 그래도 실패하면 그 항목은 question을 비워 두고 failed로 표시한다.
- 결과: eval_set_v2.json (id, question, in_policy, gold_pages, chunk_id, heading, chunk_text, answerable, failed)

실행: venv/bin/python experiments/week2/RAG/eval_v2/gen_questions.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "search"
sys.path.insert(0, str(ROOT))
from answer import MODEL, _get_client  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "eval_set_v2.json"

QSCHEMA = {
    "type": "object",
    "properties": {
        "answerable": {"type": "boolean"},
        "question": {"type": "string"},
    },
    "required": ["answerable", "question"],
    "additionalProperties": False,
}

SYSTEM = """너는 보험 가입자 역할로 질문을 만든다. 주어진 약관 조항을 읽고, 그 조항을 근거로 답할 수 있을 법한 고객 질문 1개를 쓴다.
규칙:
- 실제 고객이 상담 창구나 채팅에 물어볼 법한 말투로 쓴다. 예: '…인가요?', '…되나요?', '…받을 수 있나요?'
- 상황을 짧게 넣어도 좋다(예: 치료를 받은 뒤 보험금이 나오는지).
- 약관 문장을 그대로 옮기지 않는다. '제n조', '별첨', '부표', '<부표4>' 같은 조항 번호와 표기를 넣지 않는다.
- 질문은 항상 한 문장으로 쓴다. 빈 문자열은 허용하지 않는다(answerable이 false여도 질문은 쓴다).
- answerable: 조항에 질문을 만들 만한 실질 내용이 있으면 true, 이미지 설명·빈 제목·표 조각처럼 내용이 부족하면 false."""


def ask(chunk_text: str, heading: str) -> tuple[bool, str]:
    user = f"<약관 조항>\n{chunk_text}\n</약관 조항>\n\n제목 힌트: {heading}\n\n고객 질문 한 문장과 answerable을 답하라."
    msg = _get_client().messages.create(
        model=MODEL,
        max_tokens=800,
        system=SYSTEM,
        output_config={"format": {"type": "json_schema", "schema": QSCHEMA}},
        messages=[{"role": "user", "content": user}],
    )
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"질문 생성이 정상 종료되지 않음: {msg.stop_reason}")
    text = next(b.text for b in msg.content if b.type == "text")
    data = json.loads(text)
    return bool(data["answerable"]), data["question"].strip()


def main() -> None:
    sample = json.loads((HERE / "sample_chunks.json").read_text(encoding="utf-8"))
    items = []
    for i, c in enumerate(sample, start=1):
        answerable, q, failed = True, "", False
        for attempt in range(1, 4):
            try:
                answerable, q = ask(c["text"], c["heading"])
                failed = False
                break
            except RuntimeError as e:
                print(f"  재시도 {attempt}회차 실패 {c['chunk_id']}: {e}", flush=True)
                failed = True
        items.append({
            "id": f"v2-{i:02d}",
            "question": q,
            "in_policy": True,
            "gold_pages": [c["page"]],
            "chunk_id": c["chunk_id"],
            "heading": c["heading"],
            "chunk_text": c["text"],
            "answerable": answerable,
            "failed": failed,
        })
        print(items[-1]["id"], c["page"], "실패" if failed else q, flush=True)
    OUT.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print("저장:", OUT, len(items), "개, 실패", sum(x["failed"] for x in items), "개")


if __name__ == "__main__":
    main()
