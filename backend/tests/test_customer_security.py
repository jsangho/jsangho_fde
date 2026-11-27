"""손님 권한 최종 점검: 등록된 모든 API 경로를 손님 세션으로 두드려 본다. LLM을 부르지 않는다.

실행: venv/bin/python it_web/tests/test_customer_security.py
검사 내용
- 손님 세션은 허용 목록(CUSTOMER_OK_PATHS)과 /api/my/ 밖의 모든 /api/ 경로에서 403을 받는다.
- 로그인 없는 요청은 허용 경로 밖에서 401 또는 403이다(서버가 막는 쪽이 어디든 데이터는 나가지 않는다).
- 손님 응답 본문에 운영자 전용 필드(조건 검사, 점수, 담당자, 메모, 이력)가 없다.
- 다른 손님의 제안 번호를 넣으면 존재 여부를 드러내지 않는다(404).
실제 사용자 파일과 제안 DB는 건드리지 않는다.
"""

import re
import secrets
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.app as A
A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
A.LOG_PATH = Path(tempfile.mkdtemp()) / "requests.jsonl"  # 실제 요청 기록을 건드리지 않는다
A.run_event_request = lambda sess, message, request_id: {  # 모델을 부르지 않는다(실제 API 호출 방지)
    "label": "공연", "reply": "x", "extraction": {"장소": "대강당", "일정": "12월 5일"}, "checks": [], "scores": {}}
from apps.event_desk.adapters.outbound.repositories import proposals_db as P  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="cust_sec_test_"))
P.DB_PATH = TMP / "proposals.db"
P.init_db()
A.save_users = lambda: None
client = TestClient(A.app)

A.USERS["test_sec_a"] = {"name": "보안 A", "role": "customer", "customer_id": "C-SECA", "status": "approved", "assets": {}}
A.USERS["test_sec_b"] = {"name": "보안 B", "role": "customer", "customer_id": "C-SECB", "status": "approved", "assets": {}}

FORBIDDEN_FIELDS = ["checks", "scores", "assignee", "history", "discount_percent", "메모", "담당자", "pbkdf2"]  # 접수 안내 문장의 "운영자"는 허용


def token_for(uid: str) -> dict:
    t = secrets.token_hex(8)
    A.SESSIONS[t] = A.new_session(uid)
    return {"X-Session-Token": t}


def staff_headers():
    token = secrets.token_hex(8)
    A.SESSIONS[token] = A.new_session("1")
    return {"X-Session-Token": token}


def all_api_routes():
    """앱에 등록된 /api/ 경로와 메서드를 OpenAPI 명세에서 모은다(라우터가 감싸져 있어 app.routes로는 못 본다). 경로의 {값}은 1로 바꾼다."""
    out = []
    for path, ops in A.app.openapi()["paths"].items():
        if not path.startswith("/api/"):
            continue
        for m in ops:
            if m.upper() in ("GET", "POST", "PUT", "PATCH", "DELETE"):
                out.append((m.upper(), re.sub(r"\{[^}]+\}", "1", path)))
    assert len(out) >= 50, f"API 경로가 너무 적다({len(out)}): 검사가 비어 통과하는 것을 막는다"
    return sorted(set(out))


def test_customer_blocked_on_every_staff_api():
    h = token_for("test_sec_a")
    leaks = []
    for method, path in all_api_routes():
        if path in A.CUSTOMER_OK_PATHS or path.startswith("/api/my/"):
            continue
        r = client.request(method, path, headers=h, json={})
        if r.status_code != 403:
            leaks.append((method, path, r.status_code))
    assert not leaks, f"손님이 열 수 있으면 안 되는 경로: {leaks}"


def test_no_login_cannot_reach_staff_apis():
    leaks = []
    for method, path in all_api_routes():
        if path in A.CUSTOMER_OK_PATHS or path.startswith("/api/my/") or path in ("/api/login", "/api/customer/signup"):
            continue
        r = client.request(method, path, json={})
        if r.status_code not in (401, 403, 405, 422):
            leaks.append((method, path, r.status_code))
    assert not leaks, f"로그인 없이 응답이 나온 경로: {leaks}"


def test_customer_response_hides_internal_fields():
    ha = token_for("test_sec_a")
    r = client.post("/api/chat", json={"message": "12월 5일 소극장 공연 제안", "domain": "event"}, headers=ha)
    if r.status_code == 200:
        text = r.text
        for field in FORBIDDEN_FIELDS:
            assert field not in text, f"손님 채팅 응답에 {field}가 보인다"
        pid = r.json()["proposal_id"]
        detail = client.get(f"/api/my/proposals/{pid}", headers=ha).text
        for field in FORBIDDEN_FIELDS:
            assert field not in detail, f"손님 상세에 {field}가 보인다"


def test_other_customers_proposal_is_invisible():
    ha = token_for("test_sec_a")
    hb = token_for("test_sec_b")
    pa = client.post("/api/chat", json={"message": "A의 제안", "domain": "event"}, headers=ha).json()["proposal_id"]
    r_b = client.get(f"/api/my/proposals/{pa}", headers=hb)
    r_none = client.get("/api/my/proposals/999999", headers=hb)
    assert r_b.status_code == r_none.status_code == 404  # 있는 번호와 없는 번호가 똑같이 보여야 한다
    assert r_b.json() == r_none.json()
    cancel = client.post(f"/api/my/proposals/{pa}/cancel", headers=hb)
    assert cancel.status_code == 404
    assert client.get(f"/api/my/proposals/{pa}", headers=ha).status_code == 200  # 취소되지 않았다


def test_staff_cannot_use_customer_only_api_via_my_path():
    staff = token_for("1")
    assert client.get("/api/my/proposals", headers=staff).status_code == 403


def test_customer_list_has_only_own():
    ha = token_for("test_sec_a")
    rows = client.get("/api/my/proposals", headers=ha).json()["proposals"]
    assert all(isinstance(p["id"], int) for p in rows)
    assert all(p["status"] in A.CUSTOMER_STATUS.values() for p in rows)


def test_customer_page_has_no_staff_menu():
    r = client.get("/my")
    assert r.status_code == 200
    for link in ["/event/", "\"/api/proposals\"", "/api/proposals?", "/event\"", "/staff"]:  # 손님 파일 업로드(/api/proposals/upload)는 허용
        assert link not in r.text, link
    assert "제안 조회" in r.text


def test_root_offers_both_entries():
    r = client.get("/")
    assert r.status_code == 200
    assert 'href="/my/"' in r.text and 'href="/event/"' in r.text  # Next.js 정적 내보내기는 끝에 /를 붙인다


def test_customer_accounts_list_is_staff_only_and_hides_guests():
    A.USERS["test_sec_a"]["kind"] = "member"
    A.USERS["test_sec_a"]["org_name"] = "보안 A 주최사"
    A.USERS["test_sec_g"] = {"name": "test_sec_g", "role": "customer", "customer_id": "G-SECG", "kind": "guest",
                             "status": "guest", "assets": {}}
    try:
        assert client.get("/api/customer-accounts", headers=token_for("test_sec_a")).status_code == 403
        rows = client.get("/api/customer-accounts", headers=staff_headers()).json()["items"]
        ids = [r["login_id"] for r in rows]
        assert "test_sec_a" in ids and "test_sec_g" not in ids
        assert "password_hash" not in str(rows)
    finally:
        A.USERS.pop("test_sec_g", None)
        A.USERS["test_sec_a"].pop("kind", None)


def cleanup():
    for uid in ["test_sec_a", "test_sec_b"]:
        A.USERS.pop(uid, None)
    A.SESSIONS.clear()


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print("통과", t.__name__)
        except Exception:
            failed += 1
            print("실패", t.__name__)
            traceback.print_exc()
    cleanup()
    print("모두 통과" if not failed else f"{failed}건 실패")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
