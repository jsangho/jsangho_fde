"""[실험] Gemini로 판정 (gold216). Haiku 판정(raw_ptw_gold_combined.json)과 같은 후보·같은 프롬프트로 비교한다.

- 후보: llm_hdr_posmerge 두 순위를 합친 상위 10개 (raw_posmerge_gold_combined.json 재사용)
- 프롬프트: llm_hdr_pointwise.SYSTEM과 같은 0~3점 채점
- 키: 프로젝트 .env의 GEMINI_API_KEY (값은 출력하지 않는다)
- 산출: gemini/raw_gemini_gold.json (점수 원문), gemini/gemini_results.json (평가)

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/gemini/gemini_ptw_gold.py [--model gemini-3.5-flash] [--limit N]
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
ROOT = HERE.parents[4]  # 프로젝트 루트 (.env가 있는 곳)
LLM = EVAL / "llm"
sys.path.insert(0, str(LLM))
sys.path.insert(0, str(EVAL / "nolm"))
sys.stdout.reconfigure(encoding="utf-8")

import llm_hdr as L  # chunks
import llm_hdr_posmerge as M  # merge()
import llm_hdr_pointwise as PW  # SYSTEM 프롬프트 재사용
import finetune_rerank as F  # eval_order, gold216

CAND = 10


def api_key():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("GEMINI_API_KEY가 .env에 없다")


def call(model, key, system, user):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "maxOutputTokens": 4000},
    }
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.load(r)
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            raise
    return ""


def score_call(model, key, qtext, order):
    body = "\n\n".join(f"[{i + 1}] [특약: {L.chunks[c].get('special') or '없음'} / 조항: {L.chunks[c].get('clause') or '없음'}]\n{L.chunks[c]['text']}"
                        for i, c in enumerate(order))
    text = call(model, key, PW.SYSTEM, f"질문: {qtext}\n\n후보:\n{body}")
    m = re.search(r"\{.*\}", text, re.S)
    scores = {}
    try:
        raw = json.loads(m.group(0))["scores"] if m else {}
        for k, v in raw.items():
            i = int(k) - 1
            if 0 <= i < len(order):
                scores[order[i]] = float(v)
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        scores = {}
    return scores, text


def final_order(merged, scores):
    top = merged[:CAND]
    pos = {c: i for i, c in enumerate(merged)}
    ordered = sorted(top, key=lambda c: (-scores.get(c, 0), pos[c]))
    return ordered + [c for c in merged if c not in top]


def main():
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "gemini-3.5-flash"
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    key = api_key()
    golds = [g for g in F.gold216]
    if limit:
        golds = golds[:limit]
    posraw = json.loads((LLM / "raw_posmerge_gold_combined.json").read_text(encoding="utf-8"))
    haiku = json.loads((LLM / "raw_ptw_gold_combined.json").read_text(encoding="utf-8"))

    merged = {g["id"]: M.merge(posraw[g["id"]]["fwd"], posraw[g["id"]]["rev"]) for g in golds}

    def run(g):
        top = merged[g["id"]][:CAND]
        try:
            scores, text = score_call(model, key, g["question"], top)
        except Exception as e:  # 실패한 문항은 기록만 남긴다
            return g["id"], {}, f"ERR {type(e).__name__} {getattr(e, 'code', '')}"
        return g["id"], scores, text

    out = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        for qid, scores, text in ex.map(run, golds):
            out[qid] = {"scores": scores, "text": text[:2000]}
    (HERE / f"raw_gemini_gold_{model}.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")

    ok = [g for g in golds if out[g["id"]]["scores"]]
    print("판정 성공:", len(ok), "/", len(golds), flush=True)
    res = {
        "model": model,
        "gemini": F.eval_order(ok, {g["id"]: final_order(merged[g["id"]], out[g["id"]]["scores"]) for g in ok}),
        "haiku_same_set": F.eval_order(ok, {g["id"]: final_order(merged[g["id"]], haiku[g["id"]]["scores"]) for g in ok}),
    }
    print(res, flush=True)
    (HERE / f"gemini_results_{model}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
