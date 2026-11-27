"""손님 계정: 비밀번호 저장과 확인, 가입 입력 검사, 로그인 실패 제한.

표준 라이브러리만 쓴다(hashlib, secrets). 비밀번호는 평문으로 저장하지 않고 PBKDF2-SHA256 해시로 저장한다.
"""

import hashlib
import hmac
import re
import secrets
import time
import uuid

from apps.event_desk.domain.entities.submission import GUEST_MAX_PROPOSALS  # 값의 원천은 domain/submission.py

PBKDF2_ITERATIONS = 240_000
MIN_PASSWORD = 8
MAX_FAILS = 5
LOCK_SECONDS = 15 * 60

LOGIN_ID_RE = re.compile(r"^[0-9a-z가-힣_\-]{2,20}$")  # 영문 소문자, 숫자, 한글, 밑줄, 하이픈 2~20자
PHONE_RE = re.compile(r"^0\d{1,2}-?\d{3,4}-?\d{4}$")

_FAILS: dict[str, tuple[int, float]] = {}


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iters, salt, expected = stored.split("$")
    except ValueError:
        return False
    if scheme != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iters))
    return hmac.compare_digest(digest.hex(), expected)


def validate_signup(data: dict, existing_ids: set[str]) -> tuple[dict, list[str]]:
    """가입 입력을 검사한다. (정리된 값, 오류 메시지 목록)을 돌려준다."""
    errors: list[str] = []
    login_id = (data.get("login_id") or "").strip().lower()
    password = data.get("password") or ""
    org_name = (data.get("org_name") or "").strip()
    contact_name = (data.get("contact_name") or "").strip()
    contact_phone = (data.get("contact_phone") or "").strip()

    if not LOGIN_ID_RE.match(login_id):
        errors.append("로그인 ID는 영문, 숫자, 한글, 밑줄(_), 하이픈(-)으로 2~20자여야 합니다. 띄어쓰기는 쓸 수 없습니다.")
    elif login_id in existing_ids:
        errors.append("이미 사용 중인 로그인 ID입니다.")
    if len(password) < MIN_PASSWORD:
        errors.append(f"비밀번호는 {MIN_PASSWORD}자 이상이어야 합니다.")
    if not org_name or len(org_name) > 60:
        errors.append("주최사명을 입력해 주세요(60자 이하).")
    if not contact_name or len(contact_name) > 20:
        errors.append("담당자 이름을 입력해 주세요(20자 이하).")
    if not PHONE_RE.match(contact_phone):
        errors.append("연락처는 010-1234-5678 형식으로 입력해 주세요.")

    cleaned = {"login_id": login_id, "password": password, "org_name": org_name,
               "contact_name": contact_name, "contact_phone": contact_phone}
    return cleaned, errors


def new_customer_record(cleaned: dict, now: str) -> dict:
    """가입 입력으로 손님 계정 한 건을 만든다. 상태는 승인 대기다. 비밀번호는 해시로만 남긴다."""
    return {
        "name": cleaned["org_name"],
        "role": "customer",
        "customer_id": "C-" + uuid.uuid4().hex[:8].upper(),
        "status": "pending",
        "org_name": cleaned["org_name"],
        "contact_name": cleaned["contact_name"],
        "contact_phone": cleaned["contact_phone"],
        "password_hash": hash_password(cleaned["password"]),
        "created_at": now,
        "assets": {},
    }


def new_guest_record(login_id: str, password: str, now: str) -> dict:
    """미가입 계정: 로그인 ID와 비밀번호 해시만 저장한다. 주최사명, 담당자, 연락처는 저장하지 않는다.
    같은 ID와 비밀번호로 다시 들어와 보낸 제안을 본다. 승인 없이 제안을 낼 수 있다."""
    return {
        "name": login_id,
        "role": "customer",
        "customer_id": "G-" + uuid.uuid4().hex[:8].upper(),
        "kind": "guest",
        "status": "guest",
        "password_hash": hash_password(password),
        "created_at": now,
        "assets": {},
    }




def check_locked(login_id: str) -> int:
    """잠겨 있으면 남은 초를, 아니면 0을 돌려준다."""
    count, until = _FAILS.get(login_id, (0, 0.0))
    remaining = int(until - time.time())
    return remaining if remaining > 0 else 0


def record_failure(login_id: str) -> None:
    count, until = _FAILS.get(login_id, (0, 0.0))
    if until and time.time() >= until:
        count = 0
    count += 1
    until = time.time() + LOCK_SECONDS if count >= MAX_FAILS else 0.0
    _FAILS[login_id] = (count, until)


def clear_failures(login_id: str) -> None:
    _FAILS.pop(login_id, None)
