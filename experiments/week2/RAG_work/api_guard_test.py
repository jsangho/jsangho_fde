"""api_guard 테스트. 실제 API를 부르지 않는다(가짜 함수만 쓴다). 임시 폴더에 캐시를 쓴다.

실행: venv/bin/python experiments/week2/RAG_work/api_guard_test.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from api_guard import ApiGuard, BudgetExceeded

calls = []


def fake(tag):
    def f():
        calls.append(tag)
        return f"응답-{tag}"
    return f


tmp = tempfile.mkdtemp()

# 1) 드라이런: 호출 없이 수만 센다
g = ApiGuard("t", max_calls=10, dry_run=True, cache_dir=tmp)
for i in range(3):
    assert g.call(f"k{i}", fake(i), est_chars=100) is None
assert calls == [], "드라이런에서 호출이 일어났다"
assert g.planned == 3 and g.est_chars == 300
assert not Path(tmp, "t.jsonl").exists(), "드라이런이 캐시를 썼다"

# 2) 실제 호출 + 캐시: 같은 키는 두 번 부르지 않는다
g = ApiGuard("t", max_calls=10, cache_dir=tmp)
assert g.call("a", fake("a")) == "응답-a"
assert g.call("a", fake("a")) == "응답-a"
assert calls == ["a"], calls
assert g.real_calls == 1 and g.cache_hits == 1

# 3) 캐시를 새로 읽어도 적중한다(재실행 시나리오)
g2 = ApiGuard("t", max_calls=10, cache_dir=tmp)
assert g2.call("a", fake("a")) == "응답-a"
assert calls == ["a"], "재실행에서 다시 호출했다"

# 4) 상한: 넘으면 중단하고, 이미 받은 결과는 남는다
g3 = ApiGuard("u", max_calls=2, cache_dir=tmp)
g3.call("x1", fake("x1"))
g3.call("x2", fake("x2"))
try:
    g3.call("x3", fake("x3"))
    raise AssertionError("상한을 넘었는데 중단하지 않았다")
except BudgetExceeded:
    pass
assert "x3" not in calls
g4 = ApiGuard("u", max_calls=2, cache_dir=tmp)
assert g4.call("x1", fake("x1")) == "응답-x1" and g4.real_calls == 0

print(g2.report())
print("모두 통과")
