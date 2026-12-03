"""약관 질문 챗봇 (API 없이 동작): 질문을 받으면 contest_rag_v2 검색으로 근거 passage Top-5를 보여 준다.

- 검색: 벡터(multilingual-e5-small) + BM25 → RRF → 상위 5개. 로컬 모델만 쓴다.
- 답변 문장은 만들지 않는다. 근거 원문과 쪽 번호, 조항을 그대로 보여 준다(LLM 호출 없음).
- 실행: venv/bin/python experiments/week2/RAG_work/chatbot/chat.py
  질문 한 번만: venv/bin/python experiments/week2/RAG_work/chatbot/chat.py "질문"
"""

from __future__ import annotations

import sys
from pathlib import Path

RAG_V2 = Path(__file__).resolve().parents[1] / "contest_rag_v2"
sys.path.insert(0, str(RAG_V2))

import contest_rag_v2 as rag  # noqa: E402  (검색 파이프라인 재사용)

# RRF 상위 20을 dragonkue/bge-reranker-v2-m3-ko로 다시 채점한다(API 없음, CPU).
# 평가(gold216 MRR@5 0.9034, hard126 0.9094)에서 리랭커만 쓴 방식이 가장 좋았다.
rag.USE_RERANK = True


def show(question: str) -> None:
    hits = rag.retrieve(question)
    if not hits:
        print("관련 근거를 찾지 못했습니다.")
        return
    for i, h in enumerate(hits, 1):
        where = f"p.{h['page']}"
        if h["clause"]:
            where += f" · {h['clause']}"
        if h["special"]:
            where += f" · {h['special']}"
        print(f"\n[{i}] {where}  (점수 {h['score']})")
        print(h["text"])


def main() -> None:
    if len(sys.argv) > 1:
        show(" ".join(sys.argv[1:]))
        return
    print("질문을 입력하세요. 끝내려면 빈 줄 또는 Ctrl+D.")
    while True:
        try:
            q = input("\n질문> ").strip()
        except EOFError:
            break
        if not q:
            break
        show(q)


if __name__ == "__main__":
    main()
