"""문항별 few-shot 예시를 train 셋에서 검색한다 (v4용).

방식:
- train 문장들의 개체 표면형(예: "Iceland", "Republic Day")을 색인한다.
- 입력 문장의 1~4 토큰 구간 중 색인에 있는 것을 찾고, 그 표면형을 가진 train 문장을 점수화한다.
- 점수(겹치는 개체 표면형 수)가 높은 문장 k개를 고른다. 같은 표면형이 train에서 어떤 유형·경계로
  라벨링됐는지를 문맥과 함께 보여 주는 것이 목적이다.

- 출처는 train 셋뿐이다. dev/test 문장은 예시로 쓰지 않는다.
- 결정적이다 (같은 입력이면 같은 예시). 점수 동률은 train 인덱스 순서로 깬다.
"""

from collections import defaultdict

MAX_SPAN = 4
MAX_SENT_TOKENS = 40   # 예시 문장이 너무 길면 프롬프트가 커지므로 제외
MAX_ENTS = 3           # 개체가 너무 많은 문장은 제외
MAX_SURFACE_FREQ = 300  # 너무 흔한 표면형(the 등)은 색인에서 뺀다


class Retriever:
    def __init__(self, rows: list[dict]):
        self.rows = [r for r in rows
                     if 1 <= len(r["entities"]) <= MAX_ENTS and len(r["tokens"]) <= MAX_SENT_TOKENS]
        index: dict[str, list[int]] = defaultdict(list)
        for i, r in enumerate(self.rows):
            for surf in {e["text"] for e in r["entities"]}:
                index[surf].append(i)
        # 너무 흔한 표면형은 검색 신호가 약하므로 제외
        self.index = {s: ids for s, ids in index.items() if len(ids) <= MAX_SURFACE_FREQ}

    def demos(self, tokens: list[str], k: int) -> list[dict]:
        spans = set()
        for i in range(len(tokens)):
            for j in range(i + 1, min(len(tokens), i + MAX_SPAN) + 1):
                spans.add(" ".join(tokens[i:j]))
        score: dict[int, int] = defaultdict(int)
        for s in spans:
            for idx in self.index.get(s, ()):
                score[idx] += 1
        ranked = sorted(score.items(), key=lambda kv: (-kv[1], len(self.rows[kv[0]]["tokens"]), kv[0]))
        return [self.rows[idx] for idx, _ in ranked[:k]]


def type_glossary(rows: list[dict], n: int = 6) -> dict[str, list[str]]:
    """유형마다 train에서 가장 자주 나온 개체 표면형 n개 (v5 용어집). train만 쓴다."""
    from collections import Counter

    counts: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        for e in r["entities"]:
            counts[e["type"]][e["text"]] += 1
    return {ty: [s for s, _ in c.most_common(n)] for ty, c in sorted(counts.items())}
