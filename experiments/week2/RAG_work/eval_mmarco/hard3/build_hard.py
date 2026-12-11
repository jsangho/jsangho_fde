"""어려운 평가셋(인접 조항 혼동) 생성. 모델: claude-haiku-5-5만 사용.
1) 청크 A마다 가장 비슷한 다른 조항 B를 TF-IDF(char 2~3gram)로 고른다(특약 같음, 조항 다름).
2) Haiku가 A의 문장 하나에만 답이 있는 고객 질문과 근거 문장을 만든다.
3) 자동 검사: 근거가 A에 그대로 있나(2-gram 90% 이상), B만으로는 답할 수 없나(Haiku 판정), A로는 답할 수 있나(Haiku 판정).
산출: hard3/hard_gold.jsonl (score.py 형식, verified=통과 여부), hard3/hard_raw.json (원문, 탈락 사유)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/hard3/build_hard.py [N]
"""
import json, random, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL / "llm"))
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")
import anthropic
import llm_hdr as L
import score as S
MODEL = "claude-haiku-5-5"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 160
client = anthropic.Anthropic(api_key=L.api_key())
ids = [c for c in L.chunks if len(L.chunks[c]["text"]) >= 150]
texts = [L.chunks[c]["text"] for c in ids]
vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
X = vec.fit_transform(texts)
sim = (X @ X.T).toarray()
pairs = []
for i, a in enumerate(ids):
    A = L.chunks[a]
    best = None
    for j in np.argsort(-sim[i])[1:30]:
        b = ids[j]; B = L.chunks[b]
        if B.get("special", "") != A.get("special", "") or B.get("clause") == A.get("clause"):
            continue
        if sim[i][j] < 0.2:
            break
        best = b; break
    if best:
        pairs.append((a, best, float(sim[i][ids.index(best)])))
random.Random(2026).shuffle(pairs)
pairs = pairs[:N]
print("후보 쌍", len(pairs), flush=True)

GEN_SYS = ("너는 보험 약관 평가 문제를 만든다. 주어진 '정답 조항'에만 답이 있고, '비슷한 조항'으로는 답할 수 없는 고객 질문을 만든다. "
           "질문은 고객이 실제로 묻는 말투로 쓰고, 조항 번호나 조항 제목을 쓰지 않는다. "
           "근거는 정답 조항 안에 글자 그대로 있는 문장 하나다. 답은 JSON 한 개만 출력한다: {\"question\": \"...\", \"evidence\": \"...\"}")
JUDGE_SYS = "너는 약관 조항으로 질문에 답할 수 있는지 판정한다. 답은 JSON 한 개만 출력한다: {\"answerable\": true 또는 false}"

def call(system, user):
    msg = client.messages.create(model=MODEL, max_tokens=1200, system=system,
                                 messages=[{"role": "user", "content": user}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else None

def process(p):
    a, b, s = p
    A = L.chunks[a]["text"]; B = L.chunks[b]["text"]
    out = {"a": a, "b": b, "sim": s}
    try:
        g = call(GEN_SYS, f"[정답 조항]\n{A}\n\n[비슷한 조항]\n{B}")
    except Exception as e:
        out["reason"] = f"gen 오류 {e}"; return out
    if not g or not g.get("question") or not g.get("evidence"):
        out["reason"] = "생성 실패"; return out
    out.update(question=g["question"], evidence=g["evidence"])
    if S.bigrams(g["evidence"]) and sum((S.bigrams(g["evidence"]) & S.bigrams(A)).values()) / max(1, sum(S.bigrams(g["evidence"]).values())) < 0.9:
        out["reason"] = "근거가 정답 조항에 없음"; return out
    try:
        jb = call(JUDGE_SYS, f"[조항]\n{B}\n\n[질문]\n{g['question']}")
        ja = call(JUDGE_SYS, f"[조항]\n{A}\n\n[질문]\n{g['question']}")
    except Exception as e:
        out["reason"] = f"판정 오류 {e}"; return out
    out["b_answers"] = bool(jb and jb.get("answerable"))
    out["a_answers"] = bool(ja and ja.get("answerable"))
    if out["b_answers"]:
        out["reason"] = "비슷한 조항만으로도 답이 됨"
    elif not out["a_answers"]:
        out["reason"] = "정답 조항으로도 답이 안 됨"
    else:
        out["reason"] = "통과"
    return out

with ThreadPoolExecutor(max_workers=4) as ex:
    results = list(ex.map(process, pairs))
raw_path = HERE / "hard_raw.json"
raw_path.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
gold = []
for i, r in enumerate(results, 1):
    if r.get("reason") != "통과":
        continue
    gold.append({"id": f"h{i:03d}", "question": r["question"], "evidence": r["evidence"],
                 "special": L.chunks[r["a"]].get("special", ""), "verified": True, "hard": True,
                 "gold_chunk": r["a"]})
(HERE / "hard_gold.jsonl").write_text("\n".join(json.dumps(g, ensure_ascii=False) for g in gold), encoding="utf-8")
from collections import Counter
print(Counter(r.get("reason", "?") for r in results))
print("통과", len(gold), "/", len(results))
