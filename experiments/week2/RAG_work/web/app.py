"""Clausely: 약관 근거 검색 화면 서버 (API 없음, LLM 호출 없음).

- 질문을 받으면 contest_rag_v2의 검색(벡터+BM25 → RRF → 리랭커 → 상위 5)으로 근거 원문을 돌려준다.
- 답변 문장은 만들지 않는다. 화면은 근거 원문과 페이지·조항·특약만 보여 준다.
- 시작할 때 검색 모델을 한 번 올린다. 리랭커는 GPU fp16로 돌린다(CPU보다 훨씬 빠름).

실행: venv/bin/uvicorn --app-dir experiments/week2/RAG_work/web app:app --port 8100
(프로젝트 루트에서 실행. 기본 주소 http://127.0.0.1:8100)
"""
from __future__ import annotations

import os
import sys
import time
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sentence_transformers import CrossEncoder

HERE = Path(__file__).resolve().parent
RAG_V2 = HERE.parent / "contest_rag_v2"
sys.path.insert(0, str(RAG_V2))

import contest_rag_v2 as rag  # noqa: E402  (검색 파이프라인 재사용, API 없음)

# 대회 제출본(final_rewrite.py)과 같은 데이터: v3 청크와 v3 벡터 DB를 쓴다.
# 단, v3 청크의 페이지 번호는 잘못되어 있어서 고친 파일(web/data/chunks_v3_pages.jsonl)을 쓴다.
# 텍스트와 순서는 v3와 같고 페이지만 다르다(pagefix 기록 참고).
rag.CHUNKS = HERE / "data" / "chunks_v3_pages.jsonl"
rag.DB_DIR = RAG_V2 / "rerank/v3/chroma_db_v3"
# 리랭커: 작은 모델(mmarco mMiniLM)로 바꿔 CPU 서버에서 응답 시간을 줄인다.
# 큰 모델(dragonkue)은 CPU 2코어에서 질문 하나에 약 70초가 걸려 쓰지 않는다.
rag.RERANKER = os.environ.get("RERANKER_PATH", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
# 임베딩 모델도 같은 방식: 배포 이미지는 파일 경로로 읽는다(외부 다운로드 없음).
rag.EMBED_MODEL = os.environ.get("EMBED_PATH", "intfloat/multilingual-e5-small")


@lru_cache(maxsize=1)
def gpu_reranker() -> CrossEncoder:
    # GPU가 있으면 fp16 GPU, 없으면 CPU(배포 서버는 GPU가 없다).
    if torch.cuda.is_available():
        return CrossEncoder(rag.RERANKER, device="cuda", max_length=512,
                            model_kwargs={"torch_dtype": torch.float16})
    return CrossEncoder(rag.RERANKER, device="cpu", max_length=512)


# 검색 파이프라인이 리랭커를 찾을 때 이 함수를 쓰도록 바꾼다.
rag.reranker = gpu_reranker
rag.USE_RERANK = True


@asynccontextmanager
async def lifespan(app: FastAPI):
    t = time.time()
    rag.indexes()  # 벡터 DB와 BM25를 미리 올린다
    gpu_reranker()
    print(f"검색 준비 완료 {time.time() - t:.1f}s", flush=True)
    yield


app = FastAPI(title="Clausely 근거 검색", lifespan=lifespan)


class SearchIn(BaseModel):
    question: str = Field(min_length=2, max_length=300)


@app.get("/api/health")
def health():
    return {"ok": True, "answers": False, "model_calls": 0}


@app.post("/api/search")
def search(body: SearchIn):
    q = body.question.strip()
    if len(q) < 2:
        raise HTTPException(status_code=422, detail="질문을 두 글자 이상 입력하세요.")
    t = time.time()
    hits = rag.retrieve(q)
    return {
        "question": q,
        "seconds": round(time.time() - t, 2),
        "hits": [
            {"rank": i + 1, "page": h["page"], "clause": h["clause"] or "", "special": h["special"] or "",
             "text": h["text"], "score": h["score"]}
            for i, h in enumerate(hits)
        ],
    }


STATIC = HERE / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
