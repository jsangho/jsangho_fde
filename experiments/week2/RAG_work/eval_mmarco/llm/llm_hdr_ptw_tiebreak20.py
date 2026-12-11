"""[실험] 동점 깨기: ptw_union의 점수가 같은 최상위 후보들을 Haiku가 순위로 다시 고른다.

진단: 0~3점 채점은 250문항 중 242문항에서 최고점이 3점으로 몰리고, 180문항은 최고점이 동점이다.
외부 평가셋 Hit@1 오류 16건 중 13건이 최고점 동점이었다. 그래서 동점을 점수 순서가 아니라 목록 순위로 깬다.
- 대상: 최고 점수를 받은 후보가 2개 이상인 문항만
- 호출: 동점 후보 묶음을 원래 순서와 뒤집은 순서로 각각 한 번씩(문항당 2회), RRF식으로 합침
- 결과: 동점 묶음만 새 순서로 바꾸고, 나머지 순서는 ptw_union과 같다.
산출: tb_{ids}.json (제출 형식), raw_tb_{ids}.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/llm_hdr_ptw_tiebreak.py [--ids template]
"""
import json
import re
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

TB_SYSTEM = ("너는 보험 약관 검색 결과를 고르는 심사관이다. 아래 후보들은 모두 질문의 근거가 될 만하다. "
             "그중 질문에 가장 직접 답하는 passage부터 순서대로 고른다. 질문의 조건(대상, 기간, 금액, 비율, 예외 등)에 "
             "정확히 맞는 문장이 있는 passage를 가장 앞에 둔다. "
             "답은 JSON 한 개만 출력한다: {\"ranking\": [가장 좋은 번호부터 전부]}")


def rank_call(client, qtext, group):
    body = "\n\n".join(f"[{i + 1}] [특약: {L.chunks[c].get('special') or '없음'} / 조항: {L.chunks[c].get('clause') or '없음'}]\n{L.chunks[c]['text']}"
                        for i, c in enumerate(group))
    msg = client.messages.create(model=P.MODEL, max_tokens=4000, system=TB_SYSTEM,
                                 messages=[{"role": "user", "content": f"질문: {qtext}\n\n후보:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    out = []
    try:
        rk = json.loads(m.group(0))["ranking"] if m else []
        for n in rk:
            i = int(n) - 1
            if 0 <= i < len(group) and group[i] not in out:
                out.append(group[i])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        pass
    return out


def main() -> None:
    which = sys.argv[sys.argv.index("--ids") + 1] if "--ids" in sys.argv else "template"
    rows = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]
    qtext = {r["id"]: r["question"] for r in rows}
    posraw = json.loads((HERE / f"raw_posmerge_{which}.json").read_text(encoding="utf-8"))
    uraw = json.loads((HERE / f"raw_ptw_union20_{which}.json").read_text(encoding="utf-8"))

    chunk_ids = list(L.chunks.keys())
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
    X = vec.fit_transform([L.chunks[c]["text"] for c in chunk_ids])
    tf_rank = {}
    for qid in qtext:
        sims = (vec.transform([qtext[qid]]) @ X.T).toarray()[0]
        tf_rank[qid] = [chunk_ids[i] for i in np.argsort(-sims)[:TFIDF_TOP]]

    client = anthropic.Anthropic(api_key=L.api_key())

    def base_order(qid):
        merged = M.merge(posraw[qid]["fwd"], posraw[qid]["rev"])
        union = uraw[qid]["union"]
        sc = {c: (uraw[qid]["scores"].get(str(c)) or 0) for c in union}
        pos = {c: i for i, c in enumerate(merged)}
        tpos = {c: i for i, c in enumerate(tf_rank[qid])}
        ordered = sorted(union, key=lambda c: (-sc[c], pos.get(c, 999), tpos.get(c, 999)))
        return merged, union, sc, ordered

    def run(qid):
        merged, union, sc, ordered = base_order(qid)
        top = max(sc.values())
        group = [c for c in ordered if sc[c] == top]
        if len(group) < 2:
            return qid, group, None, None
        fwd = rank_call(client, qtext[qid], group)
        rev = rank_call(client, qtext[qid], list(reversed(group)))
        return qid, group, fwd, rev

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, list(qtext)))

    results, raw = [], {}
    for qid, group, fwd, rev in outs:
        merged, union, sc, ordered = base_order(qid)
        if fwd is not None:
            score = {}
            for lst in (fwd, rev):
                for pos_, c in enumerate(lst, 1):
                    score[c] = score.get(c, 0) + 1 / (60 + pos_)
            gorder = sorted(group, key=lambda c: (-score.get(c, 0), group.index(c)))
            new = []
            it = iter(gorder)
            for c in ordered:
                if sc[c] == sc[group[0]]:
                    new.append(next(it))
                else:
                    new.append(c)
            ordered = new
        rest = [c for c in merged if c not in union]
        info = P.cache30[qid]
        pool = P.rrf_pool30(qid)
        rest += sorted([c for c in pool if c not in union and c not in rest], key=lambda c: -info[c]["mm"])
        results.append({"id": qid, "question": qtext[qid], "contexts": PW.build(ordered + rest)})
        raw[qid] = {"group": group, "fwd": fwd, "rev": rev}
    (HERE / f"tb20_{which}.json").write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / f"raw_tb20_{which}.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    print("완료", which, len(results), "동점 재정렬:", sum(1 for v in raw.values() if v["fwd"] is not None), flush=True)


if __name__ == "__main__":
    main()
