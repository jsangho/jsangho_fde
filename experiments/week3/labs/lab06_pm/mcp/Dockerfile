# 실습 06 · MCP 서버
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# BM25 모델(문서 검색 sparse 벡터)을 이미지에 미리 받아 둠 → 컨테이너 실행 시 다운로드 없음
ENV FASTEMBED_CACHE_PATH=/app/.cache/fastembed
RUN python -c "from fastembed import SparseTextEmbedding; SparseTextEmbedding(model_name='Qdrant/bm25')"
COPY server.py .
# 컨테이너 밖에서 접속하려면 0.0.0.0
ENV MCP_HOST=0.0.0.0 MCP_PORT=8000
EXPOSE 8000
CMD ["python", "server.py"]
