"""임베딩 모델 비교: multilingual-e5-small, dragonkue/BGE-m3-ko, nlpai-lab/KURE-v1, (voyage-4).

- 청크: ../chunk_compare/chunks.jsonl (67개, 같은 청크로 모든 모델 비교)
- 질문: eval_questions.json (30개, 정답 청크 id 포함)
- 지표: Recall@5(정답 청크 중 상위 5개에 든 비율의 평균), Hit@1, MRR@5
- 결과: results.json, model_compare.html

voyage-4는 VOYAGE_API_KEY가 있을 때만 돌린다(.env 또는 환경변수). 없으면 '키 없음'으로 건너뛴다.

실행(프로젝트 venv):
    venv/bin/python experiments/week2/RAG_work/model_compare/compare_models.py
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CHUNKS = HERE.parent / "chunk_compare" / "chunks.jsonl"
EVAL = HERE / "eval_questions.json"
RESULTS = HERE / "results.json"
OUT_HTML = HERE / "model_compare.html"
ENV_FILE = HERE.parents[3] / ".env"  # 프로젝트 루트의 .env
TOPK = 5

MODELS = [
    {"key": "e5-small", "name": "intfloat/multilingual-e5-small", "kind": "local",
     "doc_prefix": "passage: ", "query_prefix": "query: ", "max_tokens": 512, "dim": 384},
    {"key": "bge-m3-ko", "name": "dragonkue/BGE-m3-ko", "kind": "local",
     "doc_prefix": "", "query_prefix": "", "max_tokens": 8192, "dim": 1024},
    {"key": "kure-v1", "name": "nlpai-lab/KURE-v1", "kind": "local",
     "doc_prefix": "", "query_prefix": "", "max_tokens": 8192, "dim": 1024},
    {"key": "voyage-4", "name": "voyage-4", "kind": "voyage",
     "doc_prefix": "", "query_prefix": "", "max_tokens": 32000, "dim": 1024},
]


def load_env_value(name: str) -> str:
    """환경변수, 없으면 .env에서 해당 키 값만 읽는다. 값은 출력하지 않는다."""
    if os.environ.get(name):
        return os.environ[name]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def embed_local(name: str, docs: list[str], queries: list[str], dp: str, qp: str):
    from sentence_transformers import SentenceTransformer

    t0 = time.perf_counter()
    model = SentenceTransformer(name, device="cpu")
    load_sec = time.perf_counter() - t0
    print(f"  {name}: max_seq_length={model.max_seq_length}")
    t1 = time.perf_counter()
    D = model.encode([dp + d for d in docs], normalize_embeddings=True, batch_size=16, show_progress_bar=False)
    Q = model.encode([qp + q for q in queries], normalize_embeddings=True, batch_size=16, show_progress_bar=False)
    enc_sec = time.perf_counter() - t1
    return np.asarray(D), np.asarray(Q), load_sec, enc_sec


def voyage_post(api_key: str, texts: list[str], input_type: str) -> np.ndarray:
    body = json.dumps({"input": texts, "model": "voyage-4", "input_type": input_type}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.voyageai.com/v1/embeddings", data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))["data"]
    arr = np.asarray([d["embedding"] for d in sorted(data, key=lambda x: x["index"])])
    return arr / np.linalg.norm(arr, axis=1, keepdims=True)


def embed_voyage(docs: list[str], queries: list[str]):
    key = load_env_value("VOYAGE_API_KEY")
    if not key:
        return None
    t1 = time.perf_counter()
    D = voyage_post(key, docs, "document")
    Q = voyage_post(key, queries, "query")
    return D, Q, 0.0, time.perf_counter() - t1


def score_model(D: np.ndarray, Q: np.ndarray, chunk_ids: list[str], questions: list[dict]) -> dict:
    sims = Q @ D.T  # 코사인 유사도 (정규화된 벡터)
    per_q, rec, hit1, rr = [], [], [], []
    for qi, q in enumerate(questions):
        order = np.argsort(-sims[qi])[:TOPK]
        top = [{"chunk_id": chunk_ids[j], "score": round(float(sims[qi, j]), 4),
                "gold": chunk_ids[j] in q["gold"]} for j in order]
        gold = set(q["gold"])
        found = [t for t in top if t["gold"]]
        rec.append(len(found) / len(gold))
        hit1.append(1.0 if top[0]["gold"] else 0.0)
        first = next((i + 1 for i, t in enumerate(top) if t["gold"]), None)
        rr.append(1.0 / first if first else 0.0)
        per_q.append({"id": q["id"], "top": top})
    return {
        "recall5": round(float(np.mean(rec)), 4),
        "hit1": round(float(np.mean(hit1)), 4),
        "mrr5": round(float(np.mean(rr)), 4),
        "per_question": per_q,
    }


def run(eval_path: Path, chunks_path: Path, keys: list[str], prefix: str) -> dict:
    rows = [json.loads(line) for line in chunks_path.open(encoding="utf-8")]
    chunk_ids = [r["chunk_id"] for r in rows]
    docs = [r["text"] for r in rows]
    questions = json.loads(eval_path.read_text(encoding="utf-8"))
    queries = [q["question"] for q in questions]

    out = {"n_chunks": len(rows), "n_questions": len(questions), "models": []}
    for m in [m for m in MODELS if not keys or m["key"] in keys]:
        entry = {k: m[k] for k in ("key", "name", "max_tokens", "dim")}
        try:
            if m["kind"] == "local":
                res = embed_local(m["name"], docs, queries, m["doc_prefix"], m["query_prefix"])
            else:
                res = embed_voyage(docs, queries)
            if res is None:
                entry.update({"status": "건너뜀: VOYAGE_API_KEY 없음"})
            else:
                D, Q, load_sec, enc_sec = res
                entry.update(score_model(D, Q, chunk_ids, questions))
                entry.update({"status": "완료", "load_sec": round(load_sec, 1), "encode_sec": round(enc_sec, 1)})
        except Exception as e:  # 모델 다운로드·네트워크 실패 등
            entry.update({"status": f"실패: {type(e).__name__}: {str(e)[:200]}"})
        print(f"[{m['key']}] {entry['status']}"
              + (f" · R@5 {entry['recall5']} · H@1 {entry['hit1']} · MRR@5 {entry['mrr5']}" if "recall5" in entry else ""))
        out["models"].append(entry)

    out["questions"] = questions
    out["chunks"] = {r["chunk_id"]: {"page": r["page"], "clause": r["clause"], "text": r["text"]} for r in rows}
    (HERE / f"{prefix}results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# ---- HTML ----------------------------------------------------------------

def build_html(out: dict, path: Path, title: str) -> None:
    chunks = out["chunks"]
    qmap = {q["id"]: q for q in out["questions"]}
    models = out["models"]
    done = [m for m in models if "recall5" in m]

    summary = ""
    for m in models:
        if "recall5" in m:
            cells = (f"<td>{m['recall5']:.3f}</td><td>{m['hit1']:.3f}</td><td>{m['mrr5']:.3f}</td>"
                     f"<td>{m['load_sec']}</td><td>{m['encode_sec']}</td>")
        else:
            cells = "<td colspan='5' class='muted'>" + html.escape(m["status"]) + "</td>"
        summary += (f"<tr><td class='l'><b>{html.escape(m['name'])}</b><br><span class='muted'>"
                    f"{m['dim']}차원 · 입력 {m['max_tokens']}토큰</span></td>{cells}</tr>")

    # 질문별 표: 모델마다 상위 5개, 정답은 초록
    head = "".join(f"<th>{html.escape(m['key'])}</th>" for m in done)
    body = ""
    for q in out["questions"]:
        cols = ""
        for m in done:
            pq = next(p for p in m["per_question"] if p["id"] == q["id"])
            lines = []
            for i, t in enumerate(pq["top"], 1):
                cls = "gold" if t["gold"] else ""
                c = chunks[t["chunk_id"]]
                title = html.escape(f"p.{c['page']} · {c['clause']}\n\n{c['text'][:300]}")
                lines.append(f"<div class='hit {cls}' title=\"{title}\">{i}. {t['chunk_id']} "
                             f"<span class='muted'>{t['score']:.3f}</span></div>")
            cols += f"<td>{''.join(lines)}</td>"
        gold = ", ".join(q["gold"])
        body += (f"<tr><td class='l'><b>{html.escape(q['id'])}</b> {html.escape(q['question'])}"
                 f"<div class='muted'>정답: {html.escape(gold)}</div></td>{cols}</tr>")

    doc = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  body {{ margin:0; font-family:"Noto Sans KR", system-ui, sans-serif; background:#f6f7f9; color:#1d232b; }}
  header {{ background:#fff; border-bottom:1px solid #dde1e7; padding:14px 18px; }}
  header h1 {{ font-size:17px; margin:0 0 6px; }}
  header p {{ margin:0; font-size:13px; color:#6b7480; }}
  section {{ padding:14px 18px; }}
  h2 {{ font-size:14px; margin:0 0 8px; }}
  table {{ border-collapse:collapse; background:#fff; font-size:13px; }}
  th, td {{ border:1px solid #dde1e7; padding:6px 9px; vertical-align:top; }}
  th {{ background:#fafbfc; }}
  td.l {{ min-width:220px; }}
  .muted {{ color:#6b7480; font-size:12px; }}
  .hit {{ font-family:ui-monospace,monospace; font-size:12px; padding:1px 4px; border-radius:4px; }}
  .hit.gold {{ background:#dcfce7; color:#14532d; font-weight:600; }}
  .note {{ font-size:12.5px; color:#6b7480; line-height:1.6; max-width:980px; }}
  .best {{ background:#eff6ff; }}
</style></head>
<body>
<header>
  <h1>{title}</h1>
  <p>청크 {out['n_chunks']}개 · 질문 {out['n_questions']}개(정답 청크 표기) · 같은 청크·같은 질문으로 모든 모델을 비교했다. 코사인 유사도.</p>
</header>

<section>
  <h2>요약</h2>
  <table>
    <tr><th>모델</th><th>Recall@5</th><th>Hit@1</th><th>MRR@5</th><th>모델 로딩(s)</th><th>임베딩(s)</th></tr>
    {summary}
  </table>
  <p class="note">Recall@5 = 질문마다 정답 청크 중 상위 5개에 든 비율의 평균. Hit@1 = 1위가 정답인 질문 비율. MRR@5 = 정답 순위의 역수 평균(5위 밖은 0).
  질문 {out['n_questions']}개. 청크 파일: {html.escape(out.get('chunks_file', ''))}.
  voyage-4는 VOYAGE_API_KEY가 없어 실행하지 않았다.</p>
</section>

<section>
  <h2>질문별 상위 5개 (초록 = 정답 청크, 마우스를 올리면 본문)</h2>
  <table>
    <tr><th>질문</th>{head}</tr>
    {body}
  </table>
</section>
</body></html>"""
    path.write_text(doc, encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="임베딩 모델 비교")
    ap.add_argument("--eval", default=str(EVAL), help="질문 JSON 경로")
    ap.add_argument("--models", default="", help="쉼표로 구분한 모델 키(비우면 전체)")
    ap.add_argument("--prefix", default="", help="결과 파일 접두어 (예: hard_)")
    ap.add_argument("--title", default="임베딩 모델 비교 · 약관 36~45쪽")
    ap.add_argument("--chunks", default=str(CHUNKS), help="청크 JSONL 경로 (chunk_id, text 필수)")
    args = ap.parse_args()
    keys = [k for k in args.models.split(",") if k]
    result = run(Path(args.eval), Path(args.chunks), keys, args.prefix)
    result["chunks_file"] = Path(args.chunks).name
    out_html = HERE / f"{args.prefix}model_compare.html"
    build_html(result, out_html, args.title)
    print(f"저장: {out_html}")
