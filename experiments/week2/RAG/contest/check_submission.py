"""제출 전 형식 검사. 실패 항목이 있으면 종료 코드 1.

검사: JSON 파싱, results 배열, id q001~q250 각 1회(중복·누락 없음), contexts 최대 5개,
각 passage 500자 이하, 파일 3MB 이하(MiB 기준으로 보수적으로 검사).
실행: venv/bin/python experiments/week2/RAG/contest/check_submission.py [파일]
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "submission.json"
MAX_BYTES = 3 * 1024 * 1024  # 3MB (보수적으로 MiB 기준)
errors: list[str] = []

size = path.stat().st_size
if size > MAX_BYTES:
    errors.append(f"파일 크기 {size:,}바이트, 3MB 초과")
data = json.loads(path.read_text(encoding="utf-8"))
results = data.get("results") if isinstance(data, dict) else None
if not isinstance(results, list):
    errors.append("최상위에 results 배열이 없음")
    results = []

expected = [f"q{i:03d}" for i in range(1, 251)]
ids = [r.get("id") for r in results]
dups = [k for k, v in Counter(ids).items() if v > 1]
missing = sorted(set(expected) - set(ids))
extra = sorted(set(ids) - set(expected), key=str)
if dups:
    errors.append(f"id 중복: {dups[:10]}")
if missing:
    errors.append(f"id 누락 {len(missing)}개: {missing[:10]}")
if extra:
    errors.append(f"id 형식 오류 {len(extra)}개: {extra[:10]}")

long_ctx = short_list = too_many = 0
for r in results:
    ctx = r.get("contexts")
    if not isinstance(ctx, list):
        errors.append(f"{r.get('id')}: contexts가 배열이 아님")
        continue
    if len(ctx) > 5:
        too_many += 1
    if len(ctx) == 0:
        short_list += 1
    for c in ctx:
        if not isinstance(c, str):
            errors.append(f"{r.get('id')}: passage가 문자열이 아님")
        elif len(c) > 500:
            long_ctx += 1
if too_many:
    errors.append(f"contexts 5개 초과 질문 {too_many}개")
if long_ctx:
    errors.append(f"500자 초과 passage {long_ctx}개 (채점 시 잘림)")
if short_list:
    errors.append(f"contexts가 빈 질문 {short_list}개")

print(f"파일: {path.name}, 크기 {size:,}바이트 ({size / 1024 / 1024:.2f}MB)")
print(f"문항 {len(results)}개, id 고유 {len(set(ids))}개, 질문당 passage 평균 "
      f"{sum(len(r.get('contexts', [])) for r in results) / max(len(results), 1):.2f}개")
if errors:
    print("실패:")
    for e in errors:
        print(" -", e)
    sys.exit(1)
print("형식 검사 통과: id q001~q250 고유, contexts 5개 이하, passage 500자 이하, 3MB 이하")
