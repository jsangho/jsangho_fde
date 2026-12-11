"""near-duplicate 제거 실험 (API 없음). 상위 5 안에서 앞선 passage와 2-gram 겹침이 임계값 이상이면 건너뛰고 뒤 후보로 채운다.
입력: 제출 파일 (ptw 제출 sub_w0 등). 후보는 같은 문항의 나머지 contexts(최대 10개까지). 출력: 제출 형식 파일 + score.py 채점.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/err_analysis/near_dup.py <제출파일> <임계값>
"""
import json, subprocess, sys, os
from pathlib import Path
HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
import score as S

src, thr = sys.argv[1], float(sys.argv[2])
rows = json.loads(Path(src).read_text(encoding="utf-8"))["results"]
out = []
for r in rows:
    pool = r["contexts"][:10]
    keep = []
    for c in pool:
        b = S.bigrams(c)
        dup = False
        for k in keep:
            kb = S.bigrams(k); tot = sum(b.values())
            if tot and sum((b & kb).values()) / tot >= thr:
                dup = True; break
        if not dup:
            keep.append(c)
        if len(keep) == 5:
            break
    if len(keep) < 5:
        keep += [c for c in pool if c not in keep][:5 - len(keep)]
    out.append({"id": r["id"], "question": r["question"], "contexts": keep})
p = HERE / f"nd_{thr}_{Path(src).stem}.json"
p.write_text(json.dumps({"results": out}, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", p)
subprocess.run([sys.executable, str(EVAL / "score.py"), str(src), str(p)], env={**os.environ, "GOLD": str(EVAL / "gold_combined.jsonl")}, check=True)
