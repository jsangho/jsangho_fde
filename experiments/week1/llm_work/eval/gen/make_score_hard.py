"""채점 어려운 세트 생성 (루브릭 v5 계산 규칙을 코드로 옮김). 정답은 규칙대로 자동 계산한다."""
import json, random
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "scoring_hard90.jsonl"
rng = random.Random(7)

ACTS = ["팝업 스토어 행사", "음악회", "플리마켓", "전시회", "워크숍", "체험 교실", "야외 축제 부스", "동호회 발표회"]
DATES_VALUE = ["9월 20일 오전 10시", "내년 3월 둘째 주", "12월 5일 오후 2시", "다음 달 첫째 토요일 오후"]
DATES_MONTH = ["다음 달 중", "6월", "봄", "가을 주말"]          # 월·계절만 있는 일시 (확인된 것으로 인정)
DATES_PENDING = ["일정은 정할 예정입니다.", "일시는 미정입니다.", "일정은 조율 중입니다."]
PLACES = ["대강당", "야외 광장", "시민회관", "공원 잔디밭", "문화센터 3층"]
PLACES_PENDING = ["장소는 정할 예정입니다.", "장소는 미정입니다.", "장소는 조율 중입니다."]
EQUIP = ["무선 마이크 2개", "조명 세트", "빔프로젝터", "테이블 10개"]
EXTERNAL = ["외부 업체를 섭외합니다.", "외부 강사를 초청합니다.", "행사 허가가 필요합니다.", "날씨의 영향을 받을 수 있습니다."]

def pick(weights):
    r = rng.random(); acc = 0
    for k, w in weights:
        acc += w
        if r < acc:
            return k
    return weights[-1][0]

def build(i):
    hard = False
    parts = []
    act = rng.choice(ACTS)
    parts.append(f"{act} 행사를 열고 싶습니다.")
    confirmed_count = 1          # 행사 목적
    signals = 0

    # 2 일시
    st = pick([("value", .3), ("month", .15), ("pending", .2), ("absent", .35)])
    if st == "value":
        parts.append(f"{rng.choice(DATES_VALUE)}에 진행합니다."); confirmed_count += 1
    elif st == "month":
        parts.append(f"{rng.choice(DATES_MONTH)}에 진행합니다."); confirmed_count += 1; hard = True
    elif st == "pending":
        parts.append(rng.choice(DATES_PENDING)); signals += 1; hard = True
    else:
        signals += 1
    # 3 장소
    st = pick([("value", .3), ("scheduled", .15), ("pending", .2), ("absent", .35)])
    if st == "value":
        parts.append(f"장소는 {rng.choice(PLACES)}입니다."); confirmed_count += 1
    elif st == "scheduled":
        parts.append(f"장소는 {rng.choice(PLACES)} 예정입니다."); confirmed_count += 1; hard = True
    elif st == "pending":
        parts.append(rng.choice(PLACES_PENDING)); signals += 1; hard = True
    else:
        signals += 1
    # 4 인원
    st = pick([("value", .5), ("pending", .2), ("absent", .3)])
    if st == "value":
        parts.append(f"참가자는 {rng.choice([30, 50, 80, 120, 200])}명입니다."); confirmed_count += 1
    elif st == "pending":
        parts.append("참가자는 미정입니다."); signals += 1; hard = True
    else:
        signals += 1
    # 5 예산
    st = pick([("value", .35), ("none", .2), ("pending", .2), ("absent", .25)])
    if st == "value":
        parts.append(f"예산은 {rng.choice(['300만 원', '80만 원', '1인당 2만 원'])}입니다."); confirmed_count += 1
    elif st == "none":
        parts.append("예산은 없습니다."); confirmed_count += 1; hard = True
    elif st == "pending":
        parts.append("예산은 미정입니다."); signals += 1; hard = True
    else:
        signals += 1
    # 6 장비
    st = pick([("value", .3), ("none", .2), ("pending", .2), ("absent", .3)])
    if st == "value":
        parts.append(f"장비는 {rng.choice(EQUIP)}가 필요합니다."); confirmed_count += 1
    elif st == "none":
        parts.append("장비는 필요 없습니다."); confirmed_count += 1; hard = True
    elif st == "pending":
        parts.append("장비는 미정입니다."); signals += 1; hard = True
    else:
        signals += 1
    # 7 주최 또는 연락처
    if rng.random() < .6:
        parts.append(f"주최 {rng.choice(['동호회', '문화재단', '지역 상인회', '학부모회'])}, 연락처 010-0000-0000.")
        confirmed_count += 1
    # 외부 요인 (신호 1개)
    if rng.random() < .35:
        parts.append(rng.choice(EXTERNAL)); signals += 1; hard = True

    completeness = 2 if confirmed_count >= 5 else (1 if confirmed_count >= 3 else 0)
    risk = 2 if signals >= 3 else (1 if signals == 2 else 0)
    return {"id": f"sh-{i:03d}", "question": " ".join(parts),
            "answer": {"계획완성도": completeness, "운영위험": risk},
            "difficulty": "hard" if hard else "normal"}

rows = [build(i) for i in range(1, 91)]
with OUT.open("w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
from collections import Counter
print("written", len(rows), OUT.name)
print("완성도 분포", Counter(r["answer"]["계획완성도"] for r in rows))
print("위험 분포", Counter(r["answer"]["운영위험"] for r in rows))
print("난이도", Counter(r["difficulty"] for r in rows))
