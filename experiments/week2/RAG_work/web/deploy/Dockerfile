# Clausely 약관 근거 검색 서버 (API 없음, GPU 없음, CPU 전용 ARM 서버용)
# 빌드 위치: 서버의 /home/ubuntu/clausely (이 Dockerfile과 web/, contest_rag_v2/ 를 함께 둔다)
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    RERANKER_PATH=/app/models/mmarco \
    EMBED_PATH=/app/models/e5-small \
    HF_HUB_OFFLINE=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu

# 검색 코드와 벡터 DB, 고친 청크 파일
COPY contest_rag_v2/contest_rag_v2.py /app/contest_rag_v2/contest_rag_v2.py
COPY contest_rag_v2/rerank/v3/chroma_db_v3 /app/contest_rag_v2/rerank/v3/chroma_db_v3
COPY web /app/web

# 모델 파일은 로컬에서 저장해 서버에 복사해 둔다(빌드 중 외부 다운로드 없음)
COPY models /app/models

WORKDIR /app/web
EXPOSE 8100
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8100"]
