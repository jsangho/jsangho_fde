"""평가셋 3종 생성 (각 300문항, 시드 20261126).

채점 정답은 승인된 결정(2026-11-26)을 반영한다: "모임"은 목적이 아님. 외부 신호와 장비 규칙은 v5 문구 그대로(외부 참가자는 생성하지 않음).

- 추출: 슬롯 값을 먼저 정하고 문장을 만든다. 정답은 슬롯 값에서 바로 만들어지므로 자동으로 정확하다.
- 채점: 항목별 상태(확정, 명시 없음, 미정, 누락)를 먼저 정하고 문장을 만든다.
        정답은 승인된 루브릭 v5 규칙을 코드로 적용해서 만든다. 사람이 문장을 보고 매기지 않는다.
- 분류: 어려운 패턴을 지정해서 Haiku에게 문장을 만들게 한다. 정답은 지정한 유형이다(모델 검증 아님).

출력:
  llm_W1_work/eval/extract_new300.jsonl
  llm_W1_work/eval/scoring_new300.jsonl
  llm_W1_work/eval/cls_new300.jsonl
"""

import json
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic
from dotenv import load_dotenv

EVAL_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = EVAL_DIR.parent.parent.parent
load_dotenv(PROJECT_ROOT / ".env")
MODEL = os.getenv("CLAUDE_MODEL_WORK") or "claude-haiku-5-5"  # 프로젝트 규칙: 개발 중 API 호출은 이 모델만 사용
rng = random.Random(20261126)

# ---------------------------------------------------------------- 공통 재료
PURPOSES = ["재즈 공연", "연극 공연", "밴드 공연", "전시 오프닝", "도자기 체험", "가죽공예 워크숍", "VR 체험존",
            "요리 클래스", "플리마켓", "푸드 부스 운영", "굿즈 판매", "사진 촬영 체험", "드론 쇼", "합창 발표회",
            "독서 모임", "과학 캠프", "음악회", "전통 놀이 체험", "팝업 스토어", "직원 교육 세미나"]
VENUES = ["대강당", "소극장", "야외 광장", "시민회관", "체육관", "본사 3층 회의실", "문화센터 4층", "공원 A구역", "도서관 강좌실"]
DATES = ["12월 5일 오후 2시", "11월 셋째 주 토요일", "다음 달 첫째 주 금요일", "10월 18일 저녁 7시", "5월 초 주말",
         "내년 3월 둘째 주", "이번 주 목요일 오후 4시", "9월 20일 오전 10시"]
EQUIP = [("무선 마이크", "개"), ("빔프로젝터", "대"), ("음향 장비", None), ("조명 세트", "세트"), ("돗자리", "장"),
         ("공", "개"), ("노트북", "대"), ("텐트", "동"), ("피아노", "대"), ("체험 키트", "세트")]
BUDGETS = ["300만 원", "150만 원", "1인 2만 원", "80만 원", "1,200만 원", "5만 원", "500만 원"]
ORGS = ["문화재단", "생활체육회", "인사팀", "개발팀", "동호회", "도서관", "학교 운영위원회", "기획팀"]


def phone():
    return f"010-{rng.randint(1000, 9999)}-{rng.randint(1000, 9999)}"


# ---------------------------------------------------------------- 1) 추출: 슬롯 기반
EXTRACT_TEMPLATES = [
    "{purpose}을 {where}에서 열고 싶습니다. {people}. {budget_s}{equip_s}{date_s}",
    "{date_s}{where_s}{purpose}을 준비하고 있습니다. {people}. {budget_s}{equip_s}",
    "{purpose} 제안드립니다. {where_s}{date_s}{people}. {equip_s}{budget_s}",
    "안녕하세요. {purpose} 관련해서 문의드립니다. {date_s}{where_s}{people}. {budget_s}{equip_s}",
]


def make_extract(i: int) -> dict:
    purpose = rng.choice(PURPOSES)
    where = rng.choice(VENUES) if rng.random() < 0.85 else None
    date = rng.choice(DATES) if rng.random() < 0.8 else None
    people_n = rng.choice([8, 12, 20, 25, 30, 40, 60, 80, 120, 150, 200, 300]) if rng.random() < 0.8 else None
    budget = rng.choice(BUDGETS) if rng.random() < 0.7 else None
    equip = rng.sample(EQUIP, k=rng.choice([0, 1, 1, 2])) if rng.random() < 0.8 else []

    who = rng.choice(["참가자", "관객", "인원"])
    people_s = f"{who} {people_n}명입니다" if people_n else ""
    budget_s = f"예산은 {budget}입니다. " if budget else ""
    date_s = f"일정은 {date}입니다. " if date else ""
    where_s = f"장소는 {where}입니다. " if where else ""
    equip_parts = []
    gold_equip = []
    for name, unit in equip:
        if unit is None:
            equip_parts.append(f"{name}이 필요합니다")
            gold_equip.append(name)
        else:
            q = rng.choice([1, 2, 4, 6, 8, 10, 20, 30])
            equip_parts.append(f"{name} {q}{unit}")
            gold_equip.append(f"{name} {q}{unit}")
    equip_s = (", ".join(equip_parts) + "가 필요합니다. ") if equip_parts else ""

    tpl = rng.choice(EXTRACT_TEMPLATES)
    text = tpl.format(purpose=purpose, where=where or "", people=people_s, budget_s=budget_s, equip_s=equip_s,
                      date_s=date_s, where_s=where_s)
    text = re.sub(r"\s+", " ", text).replace(" .", ".").replace("..", ".").strip()
    gold = {
        "장소": where or "없음",
        "인원": f"{people_n}명" if people_n else "없음",
        "예산": budget or "없음",
        "장비": ", ".join(gold_equip) if gold_equip else "없음",
        "일정": date or "없음",
    }
    return {"id": f"ext-g{i:03d}", "question": text, "answer": {k: gold[k] for k in ["인원", "예산", "장비", "일정"]},
            "difficulty": "normal"}


# ---------------------------------------------------------------- 2) 채점: 상태 기반 + 루브릭 v5 규칙
STATE_COMPLETE = ["확정", "명시없음", "미정", "누락"]


def make_score(i: int) -> dict:
    st = {}
    st["목적"] = "확정"
    st["일시"] = rng.choice(["확정"] * 4 + ["월단위", "미정", "누락"])
    st["장소"] = rng.choice(["확정"] * 3 + ["예정", "미정", "누락"])
    st["인원"] = rng.choice(["확정"] * 4 + ["미정", "누락"])
    st["예산"] = rng.choice(["확정"] * 3 + ["명시없음", "협의", "미정", "누락"])
    st["장비"] = rng.choice(["확정"] * 3 + ["명시없음", "미정", "누락"])
    st["연락처"] = rng.choice(["확정", "누락"])
    st["외부"] = rng.choice(["없음"] * 4 + ["외부업체", "허가", "날씨"])

    purpose = rng.choice(PURPOSES)
    parts = [f"{purpose} 행사를 열고 싶습니다."]
    # 일시
    if st["일시"] == "확정":
        parts.append(f"{rng.choice(DATES)}에 진행합니다.")
    elif st["일시"] == "월단위":
        parts.append(f"{rng.choice(['6월', '다음 달 중', '가을', '봄', '1월 중'])}에 진행합니다.")
    elif st["일시"] == "미정":
        parts.append("날짜는 아직 정하지 못했습니다.")
    # 장소
    if st["장소"] == "확정":
        parts.append(f"장소는 {rng.choice(VENUES)}입니다.")
    elif st["장소"] == "예정":
        parts.append(f"장소는 {rng.choice(VENUES)}로 예정입니다.")
    elif st["장소"] == "미정":
        parts.append("장소는 조율 중입니다.")
    # 인원
    if st["인원"] == "확정":
        parts.append(f"참가자는 {rng.choice([10, 20, 30, 50, 80, 120, 200])}명입니다.")
    elif st["인원"] == "미정":
        parts.append("인원은 미정입니다.")
    # 예산
    if st["예산"] == "확정":
        parts.append(f"예산은 {rng.choice(BUDGETS)}입니다.")
    elif st["예산"] == "명시없음":
        parts.append("예산은 없습니다.")
    elif st["예산"] == "협의":
        parts.append("예산은 협의 중입니다.")
    elif st["예산"] == "미정":
        parts.append("예산은 미정입니다.")
    # 장비
    if st["장비"] == "확정":
        parts.append(f"{rng.choice(EQUIP)[0]}이 필요합니다.")
    elif st["장비"] == "명시없음":
        parts.append("장비는 필요 없습니다.")
    elif st["장비"] == "미정":
        parts.append("장비는 아직 정하지 못했습니다.")
    # 연락처
    if st["연락처"] == "확정":
        parts.append(f"주최 {rng.choice(ORGS)}, 연락처 {phone()}.")
    # 외부
    ext = {"외부업체": "외부 업체를 섭외합니다.", "허가": "허가 신청이 필요합니다.", "날씨": "날씨에 따라 달라질 수 있습니다."}
    if st["외부"] in ext:
        parts.append(ext[st["외부"]])
    text = " ".join(parts)

    # 루브릭 v5 규칙 적용
    c_items = {
        "목적": not purpose.endswith("모임"),  # 승인(2026-11-26): "모임"은 활동이 드러나지 않아 목적이 아님
        "일시": st["일시"] in ("확정", "월단위"),
        "장소": st["장소"] in ("확정", "예정"),
        "인원": st["인원"] == "확정",
        "예산": st["예산"] in ("확정", "명시없음"),
        "장비": st["장비"] in ("확정", "명시없음"),
        "주최·연락처": st["연락처"] == "확정",
    }
    completeness = sum(c_items.values())
    plan = 2 if completeness >= 5 else (1 if completeness >= 3 else 0)
    signals = [
        st["장소"] in ("미정", "누락"),
        st["일시"] in ("미정", "누락"),
        st["예산"] in ("협의", "미정", "누락"),
        st["인원"] in ("미정", "누락"),
        st["장비"] in ("미정", "누락"),
        st["외부"] != "없음",
    ]
    n_sig = sum(signals)
    risk = 2 if n_sig >= 3 else (1 if n_sig == 2 else 0)
    return {"id": f"sc-g{i:03d}", "question": text, "answer": {"계획완성도": plan, "운영위험": risk},
            "states": st, "difficulty": "normal"}


# ---------------------------------------------------------------- 3) 분류: 어려운 패턴, Haiku 생성
HARD_PATTERNS = {
    "공연": [
        "부정문: 판매나 체험은 하지 않고 무대 공연만 원한다고 명시",
        "겉보기: 참가 신청이나 참가비가 있지만 관객이 관람만 하는 공연",
        "겉보기: 관객 질문이나 소통 코너가 있지만 중심은 무대 공연인 경우",
        "혼합: 행사 중 체험 부스가 있지만 핵심은 공연 한 편인 경우",
        "용어: '워크숍', '클래스', '판매'라는 단어가 나오지만 실제로는 무대 공연인 경우",
        "간접: 무대 시연, 쇼 형식으로 보여 주는 행사(관객은 객석에서 관람)",
    ],
    "체험": [
        "부정문: 판매나 공연이 아니라 직접 해 보는 체험이라고 명시",
        "겉보기: 음식이나 음료를 만들지만 판매하지 않는 체험",
        "겉보기: 무대 위에서 하지만 참가자가 직접 연기하거나 연주하는 체험",
        "혼합: 체험 후 완성품을 가져가고 판매 부스는 없는 워크숍",
        "용어: '공연', '전시', '판매'라는 단어가 나오지만 참가자가 직접 만드는 체험",
        "간접: 참가비가 있지만 주된 활동은 참가자가 직접 해 보는 것",
    ],
    "판매": [
        "부정문: 체험이나 공연은 없고 상품 판매 부스만 원한다고 명시",
        "겉보기: 시식, 시연, 체험이 있지만 목적은 현장 구매",
        "겉보기: 워크숍이나 클래스처럼 보이지만 키트나 완성품을 파는 것이 목적",
        "혼합: 무대 공연이 있지만 굿즈 판매 부스가 중심인 경우",
        "용어: '체험 키트', '공연 굿즈'라는 단어가 나오지만 판매가 목적",
        "간접: 대여, 주문 제작, 예약 판매처럼 파는 방식이 다양한 경우",
    ],
}


def call_haiku_json(client, prompt: str) -> list:
    resp = client.messages.create(model=MODEL, max_tokens=4096,
                                  messages=[{"role": "user", "content": prompt}])
    text = "".join(b.text for b in resp.content if b.type == "text")
    m = re.search(r"\[.*\]", text, re.S)
    return json.loads(m.group(0)) if m else []


def make_cls(client) -> list:
    jobs = []
    for label, patterns in HARD_PATTERNS.items():
        for k in range(10):  # 유형당 10번 호출, 호출당 10문항 -> 약 300문항 (중복 제거 후)
            pat = patterns[k % len(patterns)]
            jobs.append((label, pat))

    def run(job):
        label, pat = job
        prompt = (
            "행사 기획사에 들어온 행사 제안 문의를 10개 써 주세요. 각 문의는 한두 문장이고, 실제 제안서처럼 씁니다.\n"
            f"정답 유형은 '{label}'입니다 (공연, 체험, 판매 중 하나).\n"
            f"이번에 쓸 어려운 패턴: {pat}\n"
            "조건: 유형 이름(공연, 체험, 판매)을 문장에 쓰지 마세요. 정답을 알려 주는 표현을 쓰지 마세요. "
            "각 문항은 서로 다른 행사로 쓰세요. 문항마다 장소, 날짜, 인원 중 일부를 넣으세요.\n"
            "출력은 JSON 문자열 배열만 쓰세요. 예: [\"...\", \"...\"]"
        )
        try:
            items = call_haiku_json(client, prompt)
        except Exception as e:  # 호출 실패는 건너뛴다
            print("skip", label, pat[:20], type(e).__name__, file=sys.stderr)
            items = []
        return [(label, pat, s) for s in items if isinstance(s, str) and len(s) > 10]

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, jobs))
    flat = [x for r in results for x in r]
    seen, out = set(), []
    for label, pat, text in flat:
        key = re.sub(r"\s+", "", text)
        if key in seen:
            continue
        seen.add(key)
        out.append((label, pat, text))
    return out


def main() -> None:
    n = 300
    # 추출
    ext = []
    seen = set()
    while len(ext) < n:
        item = make_extract(len(ext) + 1)
        if item["question"] in seen:
            continue
        seen.add(item["question"])
        ext.append(item)
    with (EVAL_DIR / "extract_new300.jsonl").open("w", encoding="utf-8") as f:
        for r in ext:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # 채점 (규칙 기반 정답)
    sc = []
    seen = set()
    while len(sc) < n:
        item = make_score(len(sc) + 1)
        if item["question"] in seen:
            continue
        seen.add(item["question"])
        sc.append(item)
    with (EVAL_DIR / "scoring_new300.jsonl").open("w", encoding="utf-8") as f:
        for r in sc:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # 분류 (어려운 패턴, Haiku 생성, 정답은 지정 유형)
    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))
    cls = make_cls(client)
    rows = []
    for i, (label, pat, text) in enumerate(cls, 1):
        rows.append({"id": f"clg-{i:03d}", "question": text, "answer": label, "difficulty": "hard", "pattern": pat})
    with (EVAL_DIR / "cls_new300.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    from collections import Counter
    print("extract", len(ext), "scoring", len(sc), "classification", len(rows), Counter(r["answer"] for r in rows))


if __name__ == "__main__":
    main()
