"""[실험] 점수 방식 + 후보 합치기: 위치 합치기 상위 10개와 문자 n-gram TF-IDF 상위 10개를 합쳐 Haiku가 0~3점으로 채점한다.

목적: 외부 평가셋(ext)에서 파이프라인 후보 40에 없던 정답(Hit@5 누락 7문항)을 되찾는다.
주의: ext 라벨도 TF-IDF Top-60 후보에서 만들었으므로, 이 실험의 ext 점수는 위로 치우친다. 대회 점수로 확인해야 한다.
- 후보: posmerge 상위 10 ∪ TF-IDF 상위 10 (중복 제거, 최대 20)
- 호출: 문항당 1회 (llm_hdr_pointwise.score_call 재사용)
- 정렬: 점수 내림차순, 같은 점수는 posmerge 순서, 그다음 TF-IDF 순서. 나머지는 posmerge 나머지와 mmarco 점수로 채운다.
산출: ptw_union_{ids}.json, raw_ptw_union_{ids}.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/llm_hdr_ptw_union.py [--ids template|gold_combined]
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

import llm_hdr as L
import llm_hdr_pool40 as P
import llm_hdr_posmerge as M
import llm_hdr_pointwise as PW

TFIDF_TOP = 20
MERGED_TOP = 10


def main() -> None:
    which = sys.argv[sys.argv.index("--ids") + 1] if "--ids" in sys.argv else "template"
    if which == "template":
        rows = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]
    else:
        rows = [json.loads(l) for l in (EVAL / f"{which}.jsonl").open(encoding="utf-8")]
    qtext = {r["id"]: r["question"] for r in rows}
    posraw = json.loads((HERE / f"raw_posmerge_{which}.json").read_text(encoding="utf-8"))

    chunk_ids = list(L.chunks.keys())
    texts = [L.chunks[c]["text"] for c in chunk_ids]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
    X = vec.fit_transform(texts)
    tmpl = {q["id"]: q["question"] for q in json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]}
    tf_rank = {}
    for qid in qtext:
        qv = vec.transform([tmpl.get(qid, qtext[qid])])
        sims = (qv @ X.T).toarray()[0]
        tf_rank[qid] = [chunk_ids[i] for i in np.argsort(-sims)[:TFIDF_TOP]]

    client = anthropic.Anthropic(api_key=L.api_key())

    def run(qid):
        merged = M.merge(posraw[qid]["fwd"], posraw[qid]["rev"])
        top_m = merged[:MERGED_TOP]
        union = list(dict.fromkeys(top_m + tf_rank[qid]))
        scores, text = PW.score_call(client, qtext[qid], union)
        return qid, merged, union, scores, text

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, list(qtext)))

    results, raw = [], {}
    for qid, merged, union, scores, text in outs:
        pos = {c: i for i, c in enumerate(merged)}
        tpos = {c: i for i, c in enumerate(tf_rank[qid])}
        ordered = sorted(union, key=lambda c: (-scores.get(c, 0), pos.get(c, 999), tpos.get(c, 999)))
        rest = [c for c in merged if c not in union]
        info = P.cache30[qid] if qid in P.cache30 else {}
        pool = P.rrf_pool30(qid)
        rest += sorted([c for c in pool if c not in union and c not in rest], key=lambda c: -info.get(c, {}).get("mm", 0))
        results.append({"id": qid, "question": qtext[qid], "contexts": PW.build(ordered + rest)})
        raw[qid] = {"union": union, "scores": {str(c): scores.get(c) for c in union}, "text": text}
    (HERE / f"ptw_union20_{which}.json").write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / f"raw_ptw_union20_{which}.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    print("완료", which, len(results), "점수 없음:", sum(1 for v in raw.values() if not v["scores"]), flush=True)


if __name__ == "__main__":
    main()
