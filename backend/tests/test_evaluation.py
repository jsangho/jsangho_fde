"""평가 보고서 API 검사: 보고서가 없을 때의 404, 있을 때 조각 HTML을 그대로 주는지. 임시 파일만 쓴다.

실행: venv/bin/python backend/tests/test_evaluation.py
"""

import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.evaluation_page import EvaluationPageError, EvaluationPageService  # noqa: E402


class FakeStore:
    def __init__(self, body_exists=True):
        self._exists = body_exists
    def body_exists(self): return self._exists
    def read_body(self): return "<table>표</table>"


def test_missing_report_is_404_with_message():
    try:
        EvaluationPageService(FakeStore(False)).fragment()
    except EvaluationPageError as e:
        assert (e.status, e.detail) == (404, "평가 보고서가 아직 없습니다. build_report.py를 먼저 실행하세요.")
        return
    raise AssertionError("404 expected")


def test_fragment_is_returned_as_is():
    assert EvaluationPageService(FakeStore()).fragment() == "<table>표</table>"


def test_http_route_serves_report_fragment():
    import secrets
    import core.app as A
    from fastapi.testclient import TestClient
    body = Path(tempfile.mkdtemp()) / "report_body.html"
    body.write_text("<table>조각</table>", encoding="utf-8")
    saved_body, saved_file = A.EVAL_REPORT_BODY, A.SESSIONS_FILE
    A.EVAL_REPORT_BODY = body
    A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
    token = secrets.token_hex(8)
    A.SESSIONS[token] = A.new_session("1")  # 운영 계정(staff) 세션
    client = TestClient(A.app)
    try:
        r = client.get("/api/evaluation/report", headers={"X-Session-Token": token})
        anon = client.get("/api/evaluation/report")
    finally:
        A.EVAL_REPORT_BODY, A.SESSIONS_FILE = saved_body, saved_file
        A.SESSIONS.pop(token, None)
    assert r.status_code == 200 and r.text == "<table>조각</table>" and r.headers["content-type"].startswith("text/html")
    assert anon.status_code in (401, 403)  # 로그인 없이는 보고서가 나오지 않는다



def main() -> int:
    fails = 0
    for name, fn in [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]:
        try:
            fn()
            print("통과", name)
        except Exception:
            fails += 1
            print("실패", name)
            traceback.print_exc()
    print("모두 통과" if not fails else f"{fails}건 실패")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
