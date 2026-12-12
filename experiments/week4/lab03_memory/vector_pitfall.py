"""VectorDB 함정: 유사도 순서는 시간 순서가 아니다. (API 호출 없음, 로컬 임베딩만 쓴다)

슬라이드 예: 불이 났을 때 '물을 끼얹음' → '기름 화재로 폭발' → '소화기로 끔(정답)' 순서로 기록했다.
새로 불이 나서 '불이 난 상황'으로 찾으면, 질문과 말이 가까운 '물을 끼얹음'이 먼저 나온다.

고치는 방법 두 가지를 같이 보여 준다.
1) 시간 반영: 유사도 상위 후보를 뽑은 다음, 최신 기록이 앞에 오도록 다시 정렬한다.
2) 결과 기록: 저장할 때 결과(실패/성공)를 같이 넣고, 성공한 대응을 앞에 둔다.
실행: venv/bin/python experiments/week4/lab03_memory/vector_pitfall.py
"""

from memory_agent import open_store

NS = ("episode", "fire")
EPISODES = [  # (시각, 기록, 결과)
    ("2026-12-01T10:00", "불이 나서 물을 끼얹었다", "실패"),
    ("2026-12-01T10:01", "기름 화재라 물 때문에 불이 번지고 폭발했다. 게임 오버", "실패"),
    ("2026-12-01T10:05", "다시 시작해서 소화기로 불을 껐다. 이게 정답", "성공"),
]
QUERY = "불이 난 상황"


def show(title, rows):
    print(f"\n[{title}]")
    for i, (score, v) in enumerate(rows, 1):
        print(f"  {i}. {v['fact']}  (유사도 {score:.3f}, {v['at']}, {v['result']})")


def main():
    store = open_store(":memory:")
    for i, (at, fact, result) in enumerate(EPISODES):
        store.put(NS, f"e{i}", {"fact": fact, "at": at, "result": result})

    hits = [(h.score, h.value) for h in store.search(NS, query=QUERY, limit=3)]
    print(f"질문: {QUERY}")
    show("유사도 순서 (그대로 쓰면 함정)", hits)
    show("고침 1: 후보를 최신 순으로 다시 정렬", sorted(hits, key=lambda x: x[1]["at"], reverse=True))
    show("고침 2: 성공한 대응 먼저, 그다음 최신 순",
         sorted(hits, key=lambda x: (x[1]["result"] == "성공", x[1]["at"]), reverse=True))


if __name__ == "__main__":
    main()
