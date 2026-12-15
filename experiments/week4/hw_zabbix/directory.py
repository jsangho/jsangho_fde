"""가상 고객·가게·메뉴 목록. 코드(C-001, S-01, O-1234)를 사람이 읽는 이름으로 바꾼다.

모두 지어낸 값이다. 같은 코드는 언제나 같은 이름이 나오도록 번호로 정한다.
"""
import hashlib

SURNAMES = "김이박최정강조윤장임한오서신권황안송류홍"
GIVEN = ["민지", "서준", "지우", "하은", "도윤", "서연", "예준", "수아", "지호", "채원",
         "현우", "다은", "건우", "유나", "시우", "소율", "준서", "예린", "우진", "하린"]

STORES = {
    "S-01": ("골목김밥 연남점", ["참치김밥", "라볶이", "돈가스김밥", "쫄면"]),
    "S-02": ("불맛짬뽕 망원점", ["차돌짬뽕", "간짜장", "탕수육 소", "볶음밥"]),
    "S-03": ("소담떡볶이 합정점", ["로제떡볶이", "모둠튀김", "순대", "치즈떡볶이"]),
    "S-04": ("새벽치킨 서교점", ["후라이드 반마리", "양념치킨", "순살 반반", "치킨무 추가"]),
    "S-05": ("온기국밥 상수점", ["돼지국밥", "순대국", "수육 소", "공깃밥 추가"]),
}


def _num(code: str) -> int:
    digits = "".join(ch for ch in code if ch.isdigit())
    return int(digits) if digits else 0


def _h(code: str) -> int:
    return int(hashlib.sha1(code.encode()).hexdigest()[:8], 16)


def customer(cid: str) -> dict:
    n = _num(cid)
    name = SURNAMES[n % len(SURNAMES)] + GIVEN[(n // len(SURNAMES) + n * 7) % len(GIVEN)]  # 400명까지 이름이 겹치지 않음
    return {"customer_id": cid, "name": name, "phone": f"010-****-{(n * 3779) % 10000:04d}"}


def store(sid: str) -> str:
    return STORES.get(sid, (f"가게 {sid}", []))[0]


def order_label(order: dict) -> dict:
    """주문 한 건을 '가게, 메뉴 외 N개, 금액'으로."""
    name, menus = STORES.get(order.get("store_id", ""), (f"가게 {order.get('store_id')}", ["메뉴"]))
    h = _h(order["order_id"])
    first = menus[h % len(menus)]
    extra = h // 7 % 3
    return {"order_id": order["order_id"], "store": name,
            "menu": first + (f" 외 {extra}개" if extra else ""),
            "amount": order.get("amount"), "created_at": order.get("created_at")}
