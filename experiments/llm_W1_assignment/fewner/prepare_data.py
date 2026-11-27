"""Few-NERD (supervised) 데이터 준비.

- 입력: data/raw/{test,validation}.parquet (HF DFKI-SLT/few-nerd, supervised config)
- 출력: data/dev.jsonl (validation에서 샘플), data/test.jsonl (test에서 샘플)

각 줄 형식:
  {"id": "...", "tokens": [...], "entities": [{"start": i, "end": j, "type": "person-actor", "text": "..."}]}
  start는 포함, end는 제외 (토큰 인덱스). 예: tokens[start:end] == 개체 토큰.

주의: HF 버전은 BIO 태그가 없어서 같은 유형의 인접 개체는 한 개로 합쳐진다.
이 한계는 원 데이터에서도 같은 방식으로 적용되므로 채점 기준을 여기에 맞춘다.
"""

import json
import random
from pathlib import Path

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
RAW = HERE / "data" / "raw"
OUT = HERE / "data"

DEV_N = 200
TEST_N = 200
SEED = 42


def label_names(parquet_path: Path) -> list[str]:
    md = pq.read_schema(parquet_path).metadata
    hf = json.loads(md[b"huggingface"])
    return hf["info"]["features"]["fine_ner_tags"]["feature"]["names"]


def to_entities(tokens: list[str], tags: list[int], names: list[str]) -> list[dict]:
    entities = []
    i = 0
    while i < len(tags):
        if tags[i] == 0:
            i += 1
            continue
        j = i
        while j + 1 < len(tags) and tags[j + 1] == tags[i]:
            j += 1
        entities.append({
            "start": i,
            "end": j + 1,
            "type": names[tags[i]],
            "text": " ".join(tokens[i:j + 1]),
        })
        i = j + 1
    return entities


def load_split(name: str) -> list[dict]:
    path = RAW / f"{name}.parquet"
    names = label_names(path)
    rows = pq.read_table(path).to_pylist()
    return [
        {
            "id": r["id"],
            "tokens": r["tokens"],
            "entities": to_entities(r["tokens"], r["fine_ner_tags"], names),
        }
        for r in rows
    ]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main() -> None:
    rng = random.Random(SEED)
    for split, n, out_name in [("validation", DEV_N, "dev.jsonl"), ("test", TEST_N, "test.jsonl")]:
        rows = load_split(split)
        # 엔티티가 하나도 없는 문장은 제외하지 않는다 (O만 맞히는 능력도 본다).
        sample = rng.sample(rows, n)
        write_jsonl(OUT / out_name, sample)
        n_ent = sum(len(r["entities"]) for r in sample)
        print(f"{split}: total={len(rows)} sampled={len(sample)} entities={n_ent} -> {out_name}")


if __name__ == "__main__":
    main()
