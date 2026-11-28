"""v3 few-shot 예시를 train 셋에서 뽑아 data/fewshot_v3.json으로 저장한다.

- 출처는 train 셋뿐이다 (dev/test는 예시에 쓰지 않는다).
- dev 오류 분석(results/fewner/dev_v2_errors.md)에서 많이 틀린 유형을 대상으로 한다.
- 문장은 짧은 것(8~25 토큰)만, 개체는 1~2개인 것만 고른다. 재현을 위해 시드를 고정한다.

사용: venv/bin/python experiments/week1/llm_assignment/fewner/build_fewshot.py
"""

import json
import random
from pathlib import Path

from prepare_data import load_split

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "fewshot_v3.json"

# dev 오류 분석에서 혼동이 많았던 유형 (사람 하위 유형, 국가/정부, 조직·장소)
TARGET_TYPES = [
    "person-politician",
    "person-other",
    "person-soldier",
    "person-athlete",
    "person-scholar",
    "person-artist/author",
    "organization-government/governmentagency",
    "location-GPE",
    "location-island",
    "product-car",
    "organization-sportsteam",
    "art-film",
]
PER_TYPE = 1
SEED = 42


def main() -> None:
    rng = random.Random(SEED)
    rows = load_split("train")
    picked = []
    for ty in TARGET_TYPES:
        cands = [
            r for r in rows
            if 8 <= len(r["tokens"]) <= 25
            and 1 <= len(r["entities"]) <= 2
            and any(e["type"] == ty for e in r["entities"])
        ]
        rng.shuffle(cands)
        for r in cands[:PER_TYPE]:
            picked.append({"id": r["id"], "tokens": r["tokens"], "entities": r["entities"]})
    OUT.write_text(json.dumps(picked, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"few-shot 예시 {len(picked)}개 -> {OUT}")


if __name__ == "__main__":
    main()
