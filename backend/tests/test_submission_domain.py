"""제출 규칙 도메인 검사. 외부 모듈(FastAPI, SQLite, LLM)을 부르지 않는다.

실행: venv/bin/python it_web/tests/test_submission_domain.py
"""

import ast
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.domain.entities import submission as D  # noqa: E402


def test_constants_match_current_values():
    assert (D.GUEST_MAX_PROPOSALS, D.GUEST_IP_MAX, D.GUEST_IP_WINDOW, D.MAX_MESSAGE_CHARS) == (5, 20, 3600, 1000)


def test_guest_limit_boundary():
    assert D.guest_limit_reached(4) is False
    assert D.guest_limit_reached(5) is True


def test_ip_limit_window_and_boundary():
    hits = [0.0] * (D.GUEST_IP_MAX - 1)
    blocked, new = D.ip_limit_reached(hits, now=10.0)
    assert blocked is False and len(new) == D.GUEST_IP_MAX
    blocked, _ = D.ip_limit_reached(new, now=10.0)
    assert blocked is True
    blocked, new = D.ip_limit_reached([0.0] * D.GUEST_IP_MAX, now=D.GUEST_IP_WINDOW + 1)
    assert blocked is False  # 창 밖 기록은 세지 않는다


def test_message_length_boundary():
    assert D.message_too_long("가" * D.MAX_MESSAGE_CHARS) is False
    assert D.message_too_long("가" * (D.MAX_MESSAGE_CHARS + 1)) is True


def test_submit_block_reason_by_status():
    assert D.submit_block_reason("approved") is None
    assert D.submit_block_reason("guest") is None
    assert D.submit_block_reason("suspended") == "suspended"
    assert D.submit_block_reason("rejected") == "rejected"
    assert D.submit_block_reason("pending") == "not_approved"


# 안쪽 계층이 import할 수 없는 모듈(전체 경로 기준). application은 포트(ports)를 쓸 수 있으므로 포트는 빼 둔다.
APP = "apps.event_desk"
LAYER_DIRS = {"domain": "apps/event_desk/domain", "application": "apps/event_desk/app/use_cases"}
FORBIDDEN = {
    "domain": {"fastapi", "sqlite3", "anthropic", "core", f"{APP}.adapters", f"{APP}.dependencies", f"{APP}.app"},
    "application": {"fastapi", "sqlite3", "anthropic", "core", f"{APP}.adapters", f"{APP}.dependencies"},
}


def _banned(name: str, banned: set) -> bool:
    return any(name == b or name.startswith(b + ".") for b in banned)


def check_layers(root: Path) -> list[str]:
    """계층 폴더에서 금지된 import를 찾아 위반 목록을 돌려준다. 계층 폴더가 없으면 실패한다(조용히 통과하지 않는다)."""
    found = []
    for layer, banned in FORBIDDEN.items():
        folder = root / LAYER_DIRS[layer]
        assert folder.is_dir(), f"계층 폴더가 없다: {folder}"
        for path in folder.rglob("*.py"):
            rel = path.relative_to(root / LAYER_DIRS[layer])
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                for n in names:
                    if _banned(n, banned):
                        found.append(f"{layer}/{rel} imports {n}")
    return found


def test_inner_layers_import_no_outer_modules():
    assert check_layers(Path(__file__).resolve().parents[1]) == []


def test_layer_check_detects_a_violation():  # 검사가 실제로 실패할 수 있음을 확인(임시 폴더)
    import tempfile
    root = Path(tempfile.mkdtemp())
    (root / LAYER_DIRS["domain"]).mkdir(parents=True)
    (root / LAYER_DIRS["domain"] / "bad.py").write_text("import sqlite3\n", encoding="utf-8")
    (root / LAYER_DIRS["application"]).mkdir(parents=True)
    (root / LAYER_DIRS["application"] / "ok.py").write_text("import os\n", encoding="utf-8")
    assert check_layers(root) == ["domain/bad.py imports sqlite3"]


def test_memory_hit_log_counts_per_ip():
    from apps.event_desk.adapters.outbound.repositories.stores import MemoryHitLog
    log = MemoryHitLog()
    for i in range(D.GUEST_IP_MAX):
        assert log.hit("1.1.1.1", float(i)) is False
    assert log.hit("1.1.1.1", float(D.GUEST_IP_MAX)) is True
    assert log.hit("2.2.2.2", float(D.GUEST_IP_MAX)) is False  # 주소가 다르면 따로 센다


def test_ip_limit_is_exact_under_concurrent_hits():
    import threading
    from apps.event_desk.adapters.outbound.repositories.stores import MemoryHitLog
    log = MemoryHitLog()
    n = 50
    barrier = threading.Barrier(n)
    results = []
    lock = threading.Lock()

    def worker():
        barrier.wait()
        blocked = log.hit("9.9.9.9", 1.0)
        with lock:
            results.append(blocked)

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count(False) == D.GUEST_IP_MAX, results.count(False)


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
