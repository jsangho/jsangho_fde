"""API 호출 안전장치: 드라이런, 호출 상한, 결과 캐시.

API를 부르는 실험 스크립트는 실제 호출을 guard.call()로 감싼다.
- dry_run=True: 호출하지 않고, 몇 번 호출할지와 대략의 글자 수만 센다. 캐시에 있는 호출은 건너뛴다.
- max_calls: 실제 호출이 이 수를 넘으면 BudgetExceeded를 던지고, 지금까지 결과는 캐시에 남아 있다.
- 캐시: (키 -> 응답)을 jsonl에 쌓는다. 같은 키(질문, 모델, 프롬프트 버전 등)는 다시 호출하지 않는다.

사용 예:
    from api_guard import ApiGuard
    guard = ApiGuard("rw_pair", max_calls=400, dry_run=True)
    out = guard.call(key=f"{qid}|{MODEL}|pairv1", fn=lambda: real_call(prompt), est_chars=len(prompt))
    print(guard.report())

토큰 수는 글자 수로 추정한다(한국어는 대략 글자 두 개당 1토큰, 실제와 다를 수 있다).
"""
import hashlib
import json
from pathlib import Path

DEFAULT_CACHE_DIR = Path(__file__).resolve().parent / "api_cache"


class BudgetExceeded(RuntimeError):
    pass


class ApiGuard:
    def __init__(self, name, max_calls, dry_run=False, cache=True, cache_dir=None):
        self.name = name
        self.max_calls = max_calls
        self.dry_run = dry_run
        self.use_cache = cache
        self.cache_dir = Path(cache_dir) if cache_dir else DEFAULT_CACHE_DIR
        self.cache_path = self.cache_dir / f"{name}.jsonl"
        self.store = {}
        if self.use_cache and self.cache_path.exists():
            for line in self.cache_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.store[rec["k"]] = rec["v"]
        self.real_calls = 0
        self.cache_hits = 0
        self.planned = 0
        self.est_chars = 0

    @staticmethod
    def _h(key):
        return hashlib.sha256(key.encode("utf-8")).hexdigest()

    def call(self, key, fn, est_chars=0):
        h = self._h(key)
        if h in self.store:
            self.cache_hits += 1
            return self.store[h]
        self.planned += 1
        self.est_chars += est_chars
        if self.dry_run:
            return None
        if self.real_calls >= self.max_calls:
            raise BudgetExceeded(f"{self.name}: 호출 상한 {self.max_calls}회 도달, 중단")
        out = fn()
        self.real_calls += 1
        self.store[h] = out
        if self.use_cache:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            with self.cache_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"k": h, "v": out}, ensure_ascii=False) + "\n")
        return out

    def report(self):
        mode = "드라이런(호출 안 함)" if self.dry_run else "실제 호출"
        return (f"[{self.name}] {mode} | 새로 필요한 호출 {self.planned}회 | "
                f"캐시 적중 {self.cache_hits}회 | 실제 호출 {self.real_calls}회 / 상한 {self.max_calls}회 | "
                f"입력 글자 약 {self.est_chars:,}자 (토큰 약 {self.est_chars // 2:,}개 추정)")
