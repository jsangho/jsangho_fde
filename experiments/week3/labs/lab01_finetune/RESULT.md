# 3강 실습 01 결과: Llama 3.2 3B(4bit) + KULLM-v2 LoRA

## 실행 (2026-12-16)
- 이 PC GPU(RTX 3050 6GB), 설정은 강의 노트북 그대로: r=32, 어텐션 4개(q·k·v·o), KULLM-v2 5,000건, 300 step, 배치 2×누적 4, lr 2e-4.
- 학습 파라미터 18,350,080개(전체의 1.01%). 학습 2177초(약 36분, step당 약 7초), 최대 GPU 메모리 4.31 GiB.
- 12-15 첫 실행은 19 step에서 세션 종료로 꺼졌다(`run_failed_1215.log`). 12-16 세션과 분리해(setsid) 다시 돌렸다.
- 그래프 단계는 matplotlib이 없어 실패 → 설치 후 `plot_loss.py`로 따로 그렸다.

## loss
- 처음 20 step 평균 2.105 → 마지막 20 step 평균 1.770 (300 step 평균 1.839).
- 50 step까지 빠르게 내려가고 그 뒤로는 1.8 근처에서 평평하다. ![loss](loss.png)

## 학습 전·후 답 (`before_after.md`, 탐욕 디코딩)
- 좋아진 점: 대화 형식 자기소개가 학습 전엔 베트남어로 답했는데, 학습 후엔 한국어로 답한다. 학습 형식(Alpaca)에서 덧붙이던 영어 설명("Note:", "Explanation:")이 사라지고 답만 낸다(번역 질문).
- 나빠진 점: 김치찌개 질문에서 같은 단어 반복("가루고기", "간장")이 생겼다. 자기소개(Alpaca)도 "[주제]" 반복.
- 같음: 피보나치는 전·후 거의 같다. 번역은 전·후 모두 맞다.
- 해석: 300 step(5,000건 중 2,400건만 봄)은 말투·언어를 맞추는 데는 충분하지만 내용 품질은 올리지 못했다. 반복은 탐욕 디코딩 + 짧은 학습의 흔한 결과로, repetition_penalty나 샘플링을 쓰면 줄어들 수 있다(이번엔 비교를 위해 무작위 없이 고정).

## 파일
- `finetune.py` 학습·비교, `plot_loss.py` 그래프만 다시 그리기, `before_after.md` 전·후 답, `loss.png`.
- 실행 로그(`run.log`, `run_failed_1215.log`, *.log 규칙), 어댑터(`model/`), `outputs/`(loss.csv, before_after.json), `.venv/`, `unsloth_compiled_cache/`는 git에 넣지 않는다.
