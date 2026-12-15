# experiments/week1/llm_work

행사 제안 문의를 **분류(공연·체험·판매)**, **추출(인원·예산·장비·일정)**, **채점(계획 완성도·운영 위험)** 하는 프롬프트를 버전별로 실험하고, 정답 세트로 평가하는 폴더입니다. 실제 서비스 코드는 `it_web`에 있고, 이 폴더는 프롬프트와 평가 실험을 담습니다.

## 폴더 구조

```
experiments/week1/llm_work/
├── llm_cls*.py              분류 프롬프트 버전 (v2 기준, v2_json은 JSON 출력, abl_*는 비교 실험)
├── llm_extract*.py          추출 프롬프트 버전 (v4 기준, v4_json은 JSON 출력)
├── llm_scoring*.py          채점 프롬프트 버전 (scoring_plan_v5 기준, v5_json은 JSON 출력)
├── llm_fc.py                함수 호출(도구) 실험
├── event_db.json            조건 검사용 더미 장소와 장비 데이터
└── eval/
    ├── eval_cls.py          분류 평가 (--module, --data, --rescore)
    ├── eval_extract.py      추출 평가 (--module, --data, --rescore)
    ├── eval_score_plan.py   채점 평가 (--module, --data)
    ├── eval_common.py       평가 공통 함수
    ├── export_results_xlsx.py 결과를 엑셀로 내보내기
    ├── *_tiered200.jsonl    난이도별 평가셋 (분류, 추출, 채점)
    ├── *_heldout.jsonl      검증용 세트
    ├── *_gen200.jsonl       생성된 원본 세트
    ├── gen/                 세트 생성과 정답 판정 스크립트
    │   ├── CLS_LABEL_RULES.md   분류 정답 규칙 (혼합 문의 처리)
    │   ├── make_tiered_sets.py  난이도 세트 생성
    │   ├── judge_cls_sonnet.py  분류 정답 AI 판정
    │   └── judge_score_sonnet.py 채점 정답 AI 판정
    ├── runs_cls/            분류 실행 기록 (실행별 폴더, 예측 파일, 지표)
    ├── runs_extract/        추출 실행 기록
    ├── runs_score/          채점 실행 기록
    ├── results/             전체 요약 (csv, xlsx, AI 판정 결과)
    └── review_cls_hard_expert.md  분류 검토 목록
```

## 평가 세트

| 파일 | 내용 |
|---|---|
| `cls_tiered200.jsonl` | 분류 세트 (현재 187건) |
| `extract_tiered200.jsonl` | 추출 세트 (200건) |
| `scoring_tiered200.jsonl` | 채점 세트 (200건) |
| `extract_eval.jsonl` | 추출 기준 세트 (139건, 초기 비교용) |

## 실행 방법

1. `.env`에 `CLAUDE_API_KEY`를 적습니다. 값은 코드나 문서에 쓰지 않습니다.
2. 모델은 `.env`의 `CLAUDE_MODEL_WORK`로 정합니다. 설정이 없으면 `claude-haiku-5-5`를 씁니다.
3. 분류 평가 (API 호출 발생):
   ```
   venv/bin/python experiments/week1/llm_work/eval/eval_cls.py --name <이름> --module llm_cls_v2 --data experiments/week1/llm_work/eval/cls_tiered200.jsonl
   ```
4. 추출 평가 (API 호출 발생):
   ```
   venv/bin/python experiments/week1/llm_work/eval/eval_extract.py --name <이름> --module llm_extract_v4 --data experiments/week1/llm_work/eval/extract_tiered200.jsonl
   ```
5. 채점 평가 (API 호출 발생):
   ```
   venv/bin/python experiments/week1/llm_work/eval/eval_score_plan.py --name <이름> --module llm_scoring_plan_v5 --data experiments/week1/llm_work/eval/scoring_tiered200.jsonl
   ```
6. 재채점 (API 호출 없음): 저장된 응답으로 파서나 정답을 바꾼 뒤 다시 계산합니다.
   ```
   venv/bin/python experiments/week1/llm_work/eval/eval_cls.py --rescore <run_id>
   venv/bin/python experiments/week1/llm_work/eval/eval_extract.py --rescore <run_id> --data <jsonl>
   ```
7. 평가 페이지 갱신 (API 호출 없음):
   ```
   venv/bin/python experiments/week1/llm_work/eval/gen/build_report.py
   ```
   분류 경계 세트는 3번 명령에서 `--data experiments/week1/llm_work/eval/cls_boundary90.jsonl`로 바꿔 돌립니다.

`--name`은 실행 이름이고, `--changes`에 바뀐 내용을 적으면 기록에 남습니다.

## 결과 기록

- 실행마다 `runs_*/<실행ID>/`에 예측 파일(`predictions.csv`)과 지표(`run_meta.json`)가 저장됩니다.
- 전체 요약은 `eval/results/`의 csv와 xlsx에 모입니다.
- 주요 결과는 `docs/HISTORY.md`에 기록합니다.

## 주의할 점

- 정답 판정은 현재 AI(Claude 계열)가 했습니다. 사람 검토가 아니므로 독립 검증으로 보지 않습니다.
- 분류 세트는 포화 상태입니다(187건 정확도 1.000). 모델이나 프롬프트를 비교하려면 더 어려운 세트가 필요합니다.
