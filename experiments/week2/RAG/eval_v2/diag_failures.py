"""실패 문항 진단: 보류·응답 오류 문항의 모델 원출력과 인용 검사 결과를 본다(답변기 로직 그대로)."""
import json, os, sys
os.environ["RAG_DIR"] = str(__import__("pathlib").Path(__file__).resolve().parent)
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "search"))
import answer as A
from search import retrieve

Q = {q["id"]: q for q in json.load(open("eval_set_v2.json", encoding="utf-8"))}
ids = sys.argv[1:]
for i in ids:
    q = Q[i]["question"]
    found = retrieve(q, 5)
    chunks = [c for c in found if c["score"] >= A.MIN_SCORE]
    msg = A._get_client().messages.create(
        model=A.MODEL, max_tokens=2000, system=A.RULES,
        output_config={"format": {"type": "json_schema", "schema": A.SCHEMA}},
        messages=[{"role": "user", "content": A._build_user_message(q, chunks)}])
    print(f"=== {i} stop={msg.stop_reason} out_tokens={msg.usage.output_tokens}")
    if msg.stop_reason != "end_turn":
        txt = next((b.text for b in msg.content if b.type == "text"), "")
        print("  (잘린 출력 앞 300자)", txt[:300].replace("\n", " "))
        continue
    data = json.loads(next(b.text for b in msg.content if b.type == "text"))
    cits, dropped = A._check_quotes(data.get("citations", []), chunks)
    print("  답:", data["answer"][:140].replace("\n", " "))
    print("  인용 수:", len(data.get("citations", [])), "quote 통과:", sum(c["quote_ok"] for c in cits), "번호 오류 버림:", dropped)
    for c in cits:
        if not c["quote_ok"]:
            print("   실패 quote:", c["quote"][:80])
