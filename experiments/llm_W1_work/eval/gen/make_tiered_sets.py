"""난이도별 평가셋 생성. 세 셋 모두 normal, hard, expert를 같은 파일 안에 섞어 둔다.

- 추출: 슬롯 수, 수량 표기, 협의·미정 표현, 상대 날짜, 문장 순서로 난이도를 나눈다. 정답은 슬롯에서 자동 생성.
- 채점: 항목 상태 분포(예정, 협의, 누락, 외부 의존 개수)로 난이도를 나눈다. 정답은 루브릭 v5 규칙을 코드로 적용.
- 분류: normal은 유형이 분명한 문장, hard는 단일 어려운 패턴, expert는 어려운 패턴 두 개를 겹쳐서 Haiku가 쓴다.
  정답은 지정한 유형(모델 검증 아님).

출력 (각 200문항, difficulty 필드에 normal, hard, expert):
  llm_W1_work/eval/extract_tiered200.jsonl
  llm_W1_work/eval/scoring_tiered200.jsonl
  llm_W1_work/eval/cls_tiered200.jsonl
"""

import json
import os
import random
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic
from dotenv import load_dotenv

EVAL_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = EVAL_DIR.parent.parent.parent
load_dotenv(PROJECT_ROOT / ".env")
MODEL = os.getenv("CLAUDE_MODEL_WORK") or "claude-haiku-5-5"  # 프로젝트 규칙: 개발 중 API 호출은 이 모델만 사용
TIERS = ["normal", "hard", "expert"]
rng = random.Random(20261125)

PURPOSES = ["재즈 공연", "연극 공연", "밴드 공연", "전시 오프닝", "도자기 체험", "가죽공예 워크숍", "VR 체험존",
            "요리 클래스", "플리마켓", "푸드 부스 운영", "굿즈 판매", "사진 촬영 체험", "드론 쇼", "합창 발표회",
            "독서 모임", "과학 캠프", "음악회", "전통 놀이 체험", "팝업 스토어", "직원 교육 세미나"]
VENUES = ["대강당", "소극장", "야외 광장", "시민회관", "체육관", "본사 3층 회의실", "문화센터 4층", "공원 A구역", "도서관 강좌실"]
DATES = ["12월 5일 오후 2시", "11월 셋째 주 토요일", "다음 달 첫째 주 금요일", "10월 18일 저녁 7시", "5월 초 주말",
         "내년 3월 둘째 주", "이번 주 목요일 오후 4시", "9월 20일 오전 10시"]
RELATIVE = ["다음 주", "이번 달 말", "내년 봄", "연말", "다음 학기 중"]
EQUIP = [("무선 마이크", "개"), ("빔프로젝터", "대"), ("음향 장비", None), ("조명 세트", "세트"), ("돗자리", "장"),
         ("공", "개"), ("노트북", "대"), ("텐트", "동"), ("피아노", "대"), ("체험 키트", "세트")]
BUDGETS = ["300만 원", "150만 원", "1인 2만 원", "80만 원", "1,200만 원", "5만 원", "500만 원"]
ORGS = ["문화재단", "생활체육회", "인사팀", "개발팀", "동호회", "도서관", "학교 운영위원회", "기획팀"]
KOR_NUM = {2: "두", 3: "세", 4: "네", 6: "여섯", 8: "여덟"}


def phone():
    return f"010-{rng.randint(1000, 9999)}-{rng.randint(1000, 9999)}"


def tier_pick(tier, normal, hard, expert):
    """tier에 따라 확률표에서 하나를 고른다. 세 값은 (항목, 가중치) 목록."""
    table = {"normal": normal, "hard": hard, "expert": expert}[tier]
    items = [x for x, _ in table]
    weights = [w for _, w in table]
    return rng.choices(items, weights=weights, k=1)[0]


# ---------------------------------------------------------------- 추출
def make_extract(i: int, tier: str) -> dict:
    n_equip = {"normal": [1], "hard": [2, 3], "expert": [3, 4]}[tier]
    k = rng.choice(n_equip)
    equip = rng.sample(EQUIP, k=k)
    purpose = rng.choice(PURPOSES)
    where = rng.choice(VENUES) if tier == "normal" or rng.random() < 0.8 else None
    # 일정: normal은 구체적 날짜, hard는 가끔 생략, expert는 상대 날짜 포함
    if tier == "normal":
        date_text, date_gold = rng.choice(DATES), None
        date_text_gold = date_text
    elif tier == "hard":
        date_text = rng.choice(DATES) if rng.random() < 0.8 else None
        date_text_gold = date_text
    else:
        if rng.random() < 0.5:
            date_text = rng.choice(RELATIVE)
        else:
            date_text = rng.choice(DATES)
        date_text_gold = date_text
    if tier == "normal":
        people_n = rng.choice([12, 20, 25, 30, 40, 60, 80, 120])
        people_text, people_gold = f"참가자 {people_n}명", f"{people_n}명"
        budget = rng.choice(BUDGETS)
        budget_text, budget_gold = f"예산은 {budget}입니다", budget
    elif tier == "hard":
        if rng.random() < 0.5:
            n = rng.choice([2, 3, 4, 6, 8])
            people_text, people_gold = f"참가자는 {KOR_NUM[n]} 명입니다" if n in KOR_NUM else f"참가자 {n}명", f"{n}명"
        else:
            n = rng.choice([12, 20, 25, 30, 40])
            people_text, people_gold = f"인원은 {n}명입니다", f"{n}명"
        if rng.random() < 0.3:
            budget_text, budget_gold = "예산은 협의 중입니다", "없음"
        else:
            budget = rng.choice(BUDGETS)
            budget_text, budget_gold = f"예산은 {budget}입니다", budget
    else:
        if rng.random() < 0.25:
            people_text, people_gold = "참석 인원은 아직 미정입니다", "없음"
        else:
            n = rng.choice([50, 80, 120, 150, 200, 300])
            people_text, people_gold = f"관객은 약 {n}명으로 예상합니다", f"{n}명"
        if rng.random() < 0.4:
            budget_text, budget_gold = "예산은 자부담이며 금액은 정하지 않았습니다", "없음"
        else:
            budget = rng.choice(BUDGETS)
            budget_text, budget_gold = f"예산은 {budget}입니다", budget

    equip_texts, equip_gold = [], []
    for name, unit in equip:
        if unit is None:
            equip_texts.append(f"{name}이 필요합니다")
            equip_gold.append(name)
        else:
            q = rng.choice([1, 2, 4, 6, 8, 10, 20, 30])
            if tier == "expert" and rng.random() < 0.3:
                equip_texts.append(f"{name} {KOR_NUM.get(q, str(q))}{unit}")
                equip_gold.append(f"{name} {q}{unit}")
            else:
                equip_texts.append(f"{name} {q}{unit}")
                equip_gold.append(f"{name} {q}{unit}")
    equip_s = ", ".join(equip_texts) + "가 필요합니다"

    # 문장 조립: 난이도가 높을수록 항목 순서를 섞고 연결을 줄인다
    pieces = [f"{purpose} 행사를 {where}에서 열고 싶습니다" if where else f"{purpose} 행사를 열고 싶습니다",
              f"{people_text}", budget_text, equip_s]
    if date_text:
        pieces.append(f"일정은 {date_text}입니다")
    if tier != "normal":
        rng.shuffle(pieces[1:])
    sep = ". " if tier == "normal" else rng.choice([". ", ", 그리고 ", ". 또 "])
    text = sep.join(p.strip() for p in pieces if p).strip()
    text = text.replace(", 그리고 .", ".").replace(". 또 .", ".")
    if not text.endswith("."):
        text += "."
    if tier == "expert" and rng.random() < 0.3:
        text = "안녕하세요. " + text
    gold = {
        "인원": people_gold,
        "예산": budget_gold,
        "장비": ", ".join(equip_gold),
        "일정": date_text_gold if date_text_gold else "없음",
    }
    return {"id": f"ext-t{i:03d}", "question": text, "answer": gold, "difficulty": tier}


# ---------------------------------------------------------------- 채점 (루브릭 v5를 코드로 적용)
def make_score(i: int, tier: str) -> dict:
    if tier == "normal":
        dist = {
            "일시": [("확정", 9), ("월단위", 0), ("미정", 0), ("누락", 1)],
            "장소": [("확정", 9), ("예정", 0), ("미정", 0), ("누락", 1)],
            "인원": [("확정", 9), ("미정", 0), ("누락", 1)],
            "예산": [("확정", 6), ("명시없음", 3), ("협의", 0), ("미정", 0), ("누락", 1)],
            "장비": [("확정", 6), ("명시없음", 3), ("미정", 0), ("누락", 1)],
            "연락처": [("확정", 9), ("누락", 1)],
            "외부": [("없음", 9), ("외부업체", 1)],
        }
    elif tier == "hard":
        dist = {
            "일시": [("확정", 5), ("월단위", 2), ("미정", 2), ("누락", 1)],
            "장소": [("확정", 4), ("예정", 2), ("미정", 2), ("누락", 1)],
            "인원": [("확정", 6), ("미정", 2), ("누락", 1)],
            "예산": [("확정", 4), ("명시없음", 2), ("협의", 2), ("미정", 1), ("누락", 1)],
            "장비": [("확정", 4), ("명시없음", 2), ("미정", 2), ("누락", 1)],
            "연락처": [("확정", 6), ("누락", 2)],
            "외부": [("없음", 6), ("외부업체", 2), ("허가", 1), ("날씨", 1)],
        }
    else:
        dist = {
            "일시": [("확정", 2), ("월단위", 3), ("미정", 3), ("누락", 2)],
            "장소": [("확정", 2), ("예정", 3), ("미정", 3), ("누락", 2)],
            "인원": [("확정", 3), ("미정", 3), ("누락", 2)],
            "예산": [("확정", 2), ("명시없음", 2), ("협의", 3), ("미정", 2), ("누락", 1)],
            "장비": [("확정", 2), ("명시없음", 2), ("미정", 3), ("누락", 2)],
            "연락처": [("확정", 4), ("누락", 2)],
            "외부": [("없음", 3), ("외부업체", 2), ("허가", 2), ("날씨", 2)],
        }
    st = {"목적": "확정"}
    for k, table in dist.items():
        st[k] = rng.choices([a for a, _ in table], weights=[w for _, w in table], k=1)[0]
    if tier == "expert" and st["외부"] != "없음" and rng.random() < 0.3:
        st["외부"] = st["외부"]  # 외부 의존이 둘 이상인 경우는 하나로만 센다(루브릭)

    purpose = rng.choice(PURPOSES)
    parts = [f"{purpose} 행사를 열고 싶습니다."]
    if st["일시"] == "확정":
        parts.append(f"{rng.choice(DATES)}에 진행합니다.")
    elif st["일시"] == "월단위":
        parts.append(f"{rng.choice(['6월', '다음 달 중', '가을', '봄', '1월 중'])}에 진행합니다.")
    elif st["일시"] == "미정":
        parts.append(rng.choice(["날짜는 아직 정하지 못했습니다.", "날짜는 학과에서 정할 예정입니다.", "일정은 조율 중입니다."]))
    if st["장소"] == "확정":
        parts.append(f"장소는 {rng.choice(VENUES)}입니다.")
    elif st["장소"] == "예정":
        parts.append(f"장소는 {rng.choice(VENUES)}로 예정입니다.")
    elif st["장소"] == "미정":
        parts.append(rng.choice(["장소는 조율 중입니다.", "장소는 아직 못 정했습니다."]))
    if st["인원"] == "확정":
        parts.append(f"참가자는 {rng.choice([10, 20, 30, 50, 80, 120, 200])}명입니다.")
    elif st["인원"] == "미정":
        parts.append("인원은 미정입니다.")
    if st["예산"] == "확정":
        parts.append(f"예산은 {rng.choice(BUDGETS)}입니다.")
    elif st["예산"] == "명시없음":
        parts.append("예산은 없습니다.")
    elif st["예산"] == "협의":
        parts.append("예산은 협의 중입니다.")
    elif st["예산"] == "미정":
        parts.append("예산은 미정입니다.")
    if st["장비"] == "확정":
        parts.append(f"{rng.choice(EQUIP)[0]}이 필요합니다.")
    elif st["장비"] == "명시없음":
        parts.append("장비는 필요 없습니다.")
    elif st["장비"] == "미정":
        parts.append("장비는 아직 정하지 못했습니다.")
    if st["연락처"] == "확정":
        parts.append(f"주최 {rng.choice(ORGS)}, 연락처 {phone()}.")
    ext = {"외부업체": "외부 업체를 섭외합니다.", "허가": "허가 신청이 필요합니다.", "날씨": "날씨에 따라 달라질 수 있습니다."}
    if st["외부"] in ext:
        parts.append(ext[st["외부"]])
    if tier != "normal":
        head, tail = parts[0], parts[1:]
        rng.shuffle(tail)
        parts = [head] + tail
    text = " ".join(parts)

    c_items = [
        True,
        st["일시"] in ("확정", "월단위"),
        st["장소"] in ("확정", "예정"),
        st["인원"] == "확정",
        st["예산"] in ("확정", "명시없음"),
        st["장비"] in ("확정", "명시없음"),
        st["연락처"] == "확정",
    ]
    completeness = sum(c_items)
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
    return {"id": f"sc-t{i:03d}", "question": text, "answer": {"계획완성도": plan, "운영위험": risk},
            "difficulty": tier}


# ---------------------------------------------------------------- 분류 (Haiku)
PATTERNS = {
    "공연": ["부정문: 판매나 체험은 하지 않고 무대 공연만 원한다고 명시",
             "겉보기: 참가 신청이나 참가비가 있지만 관객이 관람만 하는 공연",
             "혼합: 행사 중 체험 부스가 있지만 핵심은 공연 한 편인 경우",
             "용어: '워크숍', '클래스', '판매'라는 단어가 나오지만 실제로는 무대 공연인 경우"],
    "체험": ["부정문: 판매나 공연이 아니라 직접 해 보는 체험이라고 명시",
             "겉보기: 음식이나 음료를 만들지만 판매하지 않는 체험",
             "혼합: 체험 후 완성품을 가져가고 판매 부스는 없는 워크숍",
             "용어: '공연', '전시', '판매'라는 단어가 나오지만 참가자가 직접 만드는 체험"],
    "판매": ["부정문: 체험이나 공연은 없고 상품 판매 부스만 원한다고 명시",
             "겉보기: 시식, 시연, 체험이 있지만 목적은 현장 구매",
             "혼합: 무대 공연이 있지만 굿즈 판매 부스가 중심인 경우",
             "용어: '체험 키트', '공연 굿즈'라는 단어가 나오지만 판매가 목적"],
}
NORMAL_HINTS = ["목적이 한 번에 드러나는 평범한 제안", "장소, 일시, 인원을 포함한 전형적인 제안", "짧은 한 문장 제안"]


def call_json(client, prompt: str) -> list:
    resp = client.messages.create(model=MODEL, max_tokens=4096, messages=[{"role": "user", "content": prompt}])
    text = "".join(b.text for b in resp.content if b.type == "text")
    m = re.search(r"\[.*\]", text, re.S)
    try:
        return json.loads(m.group(0)) if m else []
    except json.JSONDecodeError:
        return []


def cls_jobs():
    jobs = []
    for label in PATTERNS:
        for _ in range(3):  # normal
            jobs.append(("normal", label, rng.choice(NORMAL_HINTS)))
        for pat in PATTERNS[label]:  # hard
            jobs.append(("hard", label, pat))
            jobs.append(("hard", label, pat))
        for _ in range(3):  # expert: 두 패턴 겹치기
            a, b = rng.sample(PATTERNS[label], 2)
            jobs.append(("expert", label, f"{a} / 그리고 {b}"))
    return jobs


def run_cls(client, job):
    tier, label, hint = job
    if tier == "normal":
        extra = f"이번 문항의 방향: {hint}. 유형이 분명해야 합니다."
    elif tier == "hard":
        extra = f"이번 패턴: {hint}"
    else:
        extra = f"이번에는 두 패턴을 함께 써서 판단을 더 어렵게 하세요: {hint}"
    prompt = (
        "행사 기획사에 들어온 행사 제안 문의를 8개 써 주세요. 실제 제안서처럼 한두 문장씩 씁니다.\n"
        f"정답 유형은 '{label}'입니다 (공연, 체험, 판매 중 하나).\n{extra}\n"
        "조건: 유형 이름(공연, 체험, 판매)을 문장에 쓰지 마세요. 정답을 알려 주는 표현을 쓰지 마세요. "
        "문항마다 다른 행사로 쓰세요. 출력은 JSON 문자열 배열만 쓰세요."
    )
    try:
        items = call_json(client, prompt)
    except Exception as e:
        print("skip", tier, label, type(e).__name__, file=sys.stderr)
        items = []
    return [(tier, label, s) for s in items if isinstance(s, str) and len(s) > 10]


def take(rows_by_tier, n_each):
    out = []
    for tier in TIERS:
        pool = rows_by_tier[tier]
        rng.shuffle(pool)
        out.extend(pool[:n_each[tier]])
    return out


def main() -> None:
    per_tier = {"normal": 67, "hard": 67, "expert": 66}

    ext_by = {t: [] for t in TIERS}
    seen = set()
    for t in TIERS:
        while len(ext_by[t]) < per_tier[t] + 5:
            item = make_extract(len(ext_by[t]) + 1, t)
            if item["question"] in seen:
                continue
            seen.add(item["question"])
            ext_by[t].append(item)
    ext = take({t: ext_by[t] for t in TIERS}, per_tier)
    for i, r in enumerate(ext, 1):
        r["id"] = f"ext-t{i:03d}"

    sc_by = {t: [] for t in TIERS}
    seen = set()
    for t in TIERS:
        while len(sc_by[t]) < per_tier[t] + 5:
            item = make_score(len(sc_by[t]) + 1, t)
            if item["question"] in seen:
                continue
            seen.add(item["question"])
            sc_by[t].append(item)
    sc = take({t: sc_by[t] for t in TIERS}, per_tier)
    for i, r in enumerate(sc, 1):
        r["id"] = f"sc-t{i:03d}"

    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda j: run_cls(client, j), cls_jobs()))
    cls_by = {t: [] for t in TIERS}
    seen = set()
    for tier, label, text in [x for r in results for x in r]:
        key = re.sub(r"\s+", "", text)
        if key in seen or any(w in text for w in ["공연 ", "체험 ", "판매 "]):
            continue
        seen.add(key)
        cls_by[tier].append({"question": text, "answer": label})
    cls_rows = []
    for t in TIERS:
        pool = cls_by[t]
        rng.shuffle(pool)
        for r in pool[: per_tier[t]]:
            cls_rows.append({"question": r["question"], "answer": r["answer"], "difficulty": t})
    for i, r in enumerate(cls_rows, 1):
        r["id"] = f"clt-{i:03d}"

    for name, rows in [("extract_tiered200.jsonl", ext), ("scoring_tiered200.jsonl", sc), ("cls_tiered200.jsonl", cls_rows)]:
        with (EVAL_DIR / name).open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(name, len(rows), dict(Counter(r["difficulty"] for r in rows)))


if __name__ == "__main__":
    main()
