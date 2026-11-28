"""어려운 채점 세트 150건 (루브릭 v5 규칙을 코드로 옮겨 정답 자동 계산).
문장 형태를 여러 가지로 섞고, 정보를 여러 문장에 흩뿌리고, 함정 표현(예약 예정, 확보 완료, 외부 참가자 등)을 넣는다."""
import json, random
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "scoring_holdout150.jsonl"
rng = random.Random(2027)

ACTS = ["팝업 스토어", "음악회", "플리마켓", "전시회", "워크숍", "체험 교실", "야외 축제 부스", "동호회 발표회", "작은 영화제"]
DATE_VAL = ["9월 20일 오전 10시", "내년 3월 둘째 주", "12월 5일 오후 2시", "다음 달 첫째 토요일 오후", "10월 12일부터 이틀간"]
DATE_MON = ["다음 달 중", "6월", "봄", "가을 주말", "11월 초"]
DATE_PEND = ["정할 예정", "아직 못 정함", "조율 중", "미정"]
PLACES = ["대강당", "야외 광장", "시민회관", "공원 잔디밭", "문화센터 3층", "지역 도서관 열람실"]
EQUIP = ["무선 마이크 2개", "조명 세트", "빔프로젝터", "테이블 10개", "음향 장비"]
ORGS = ["동호회", "문화재단", "지역 상인회", "학부모회", "청년 모임"]
EXT_SIG = ["외부 업체에 맡깁니다", "외부 강사를 모십니다", "행사 허가를 받아야 합니다", "날씨에 따라 달라질 수 있습니다",
           "지역 인사를 초청합니다"]
EXT_TRAP = ["외부에서 오는 관람객도 많을 것 같습니다", "외부 참가자도 함께 오면 좋겠습니다"]  # 숫자 없음: 인원 정보가 되지 않도록

def pick(weights):
    r = rng.random(); acc = 0
    for k, w in weights:
        acc += w
        if r < acc:
            return k
    return weights[-1][0]

def date_sents(st):
    if st == "value":
        d = rng.choice(DATE_VAL)
        return [rng.choice([f"{d}에 열립니다.", f"행사 날짜는 {d}입니다.", f"{d}로 잡았습니다."])], True, False
    if st == "month":
        m = rng.choice(DATE_MON)
        return [rng.choice([f"{m}에 하려고 합니다.", f"시기는 {m}입니다."])], True, False
    if st == "pending":
        t = rng.choice(["날짜는 정할 예정입니다.", "일정은 아직 못 정했습니다.", "일정은 조율 중입니다.", "날짜는 미정입니다."])
        return [t], False, True
    return [], False, True  # absent

def place_sents(st):
    if st == "value":
        p = rng.choice(PLACES)
        return [rng.choice([f"{p}에서 합니다.", f"장소는 {p}입니다."])], True, False
    if st == "scheduled":
        p = rng.choice(PLACES)
        return [rng.choice([f"{p}은 예약 예정입니다.", f"{p} 예약 예정입니다."])], True, False
    if st == "pending":
        p = rng.choice(["정할 예정", "아직 못 정함", "조율 중", "미정"])
        return [f"장소는 {p}입니다."], False, True
    return [], False, True

def build(i):
    hard = False
    sents = [f"{rng.choice(ACTS)} 계획이 있습니다."]
    confirmed = 1
    signals = 0

    s, c, sig = date_sents(pick([("value", .3), ("month", .15), ("pending", .2), ("absent", .35)]))
    sents += s; confirmed += c; signals += sig; hard |= (not c) or bool(s and "봄" in s[0] or s and "시기" in s[0])

    s, c, sig = place_sents(pick([("value", .3), ("scheduled", .15), ("pending", .2), ("absent", .35)]))
    sents += s; confirmed += c; signals += sig; hard |= ("예약 예정" in " ".join(s)) or (not c)

    st = pick([("value", .6), ("pending", .25), ("absent", .15)])
    if st == "value":
        n = rng.choice([30, 50, 80, 120, 200])
        sents.append(rng.choice([f"{n}명 정도 옵니다.", f"참가 인원은 {n}명입니다.", f"{n}명을 예상합니다."])); confirmed += 1
    elif st == "pending":
        sents.append("인원은 미정입니다."); signals += 1; hard = True
    else:
        signals += 1

    st = pick([("value", .4), ("none", .2), ("pending", .25), ("absent", .15)])
    if st == "value":
        a = rng.choice(["300만 원", "80만 원", "1인당 2만 원", "150만 원"])
        sents.append(rng.choice([f"예산은 {a}입니다.", f"{a}까지 쓸 수 있습니다."])); confirmed += 1
    elif st == "none":
        sents.append("예산은 없습니다."); confirmed += 1; hard = True
    elif st == "pending":
        sents.append(rng.choice(["예산은 미정입니다.", "예산은 협의 중입니다."])); signals += 1; hard = True
    else:
        signals += 1

    st = pick([("value", .35), ("none", .2), ("pending", .3), ("absent", .15)])
    if st == "value":
        e = rng.choice(EQUIP)
        sents.append(rng.choice([f"{e}가 필요합니다.", f"{e}는 이미 확보 완료했습니다.", f"{e}는 준비해 주세요."])); confirmed += 1
        hard |= "확보 완료" in sents[-1]
    elif st == "none":
        sents.append(rng.choice(["장비는 필요 없습니다.", "장비는 따로 요청하지 않습니다."])); confirmed += 1; hard = True
    elif st == "pending":
        sents.append(rng.choice(["장비는 미정입니다.", "장비는 협의가 필요합니다."])); signals += 1; hard = True
    else:
        signals += 1

    if rng.random() < .6:
        sents.append(f"주최는 {rng.choice(ORGS)}이고 연락처는 010-0000-0000입니다."); confirmed += 1
    if rng.random() < .3:
        sents.append(rng.choice(EXT_SIG)); signals += 1; hard = True
    elif rng.random() < .3:
        sents.append(rng.choice(EXT_TRAP)); hard = True

    # 정보가 여러 문장에 흩어지도록 섞되, 목적 문장은 맨 앞에 둔다
    head, rest = sents[0], sents[1:]
    rng.shuffle(rest)
    question = " ".join([head] + rest)

    completeness = 2 if confirmed >= 5 else (1 if confirmed >= 3 else 0)
    risk = 2 if signals >= 3 else (1 if signals == 2 else 0)
    return {"id": f"sh150h-{i:03d}", "question": question,
            "answer": {"계획완성도": completeness, "운영위험": risk},
            "difficulty": "hard" if hard else "normal"}

rows = [build(i) for i in range(1, 151)]
with OUT.open("w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
from collections import Counter
print("written", len(rows), OUT.name)
print("완성도", Counter(r["answer"]["계획완성도"] for r in rows), "위험", Counter(r["answer"]["운영위험"] for r in rows), "난이도", Counter(r["difficulty"] for r in rows))
