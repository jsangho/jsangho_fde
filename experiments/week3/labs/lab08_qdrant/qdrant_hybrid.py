"""3강 실습 08 · Qdrant VectorDB + BM25 하이브리드 검색 + 검색 Tool Agent (강의 슬라이드 실습 08).

강의와 다른 점(이유):
- Qdrant Cloud 대신 Qdrant 로컬 메모리 모드(QdrantClient(":memory:")). 가입·Docker 없이 같은 API.
- dense 임베딩: OpenRouter text-embedding-3-small(1536) 대신 로컬 KURE-v1(1024, 한국어). OpenRouter 키 만료.
- LLM: gpt-5.4-mini 대신 Claude haiku(../_llm.py). Agent 호출 2번(LLM 약 4~5번).
- 강의에 더한 것: dense만 / BM25만 / 하이브리드 비교, "DB에 없는 내용을 지어내지 않게" 한 Agent와 비교.
실행: venv/bin/python experiments/week3/labs/lab08_qdrant/qdrant_hybrid.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).parent))
from _llm import MODEL, build_model  # noqa: E402
from langchain.agents import create_agent  # noqa: E402
from langchain_core.documents import Document  # noqa: E402
from langchain_core.tools import StructuredTool  # noqa: E402
from langchain_huggingface import HuggingFaceEmbeddings  # noqa: E402
from langchain_qdrant import FastEmbedSparse, QdrantVectorStore, RetrievalMode  # noqa: E402
from qdrant_client import QdrantClient  # noqa: E402
from qdrant_client.models import Distance, SparseVectorParams, VectorParams  # noqa: E402

# STEP 1~2 · BM25(sparse) 모델, Qdrant 접속
sparse = FastEmbedSparse(model_name="Qdrant/bm25")
dense = HuggingFaceEmbeddings(model_name="nlpai-lab/KURE-v1", model_kwargs={"device": "cpu"})
client = QdrantClient(":memory:")
print(client.get_collections())

# STEP 3 · 컬렉션 (dense + sparse 두 칸)
COL = "db_vector"
DIM = len(dense.embed_query("차원 확인"))
if not client.collection_exists(COL):
    client.create_collection(COL, vectors_config={"dense": VectorParams(size=DIM, distance=Distance.COSINE)},
                             sparse_vectors_config={"sparse": SparseVectorParams()})


def store(mode):
    return QdrantVectorStore(client=client, collection_name=COL, embedding=dense, sparse_embedding=sparse,
                             retrieval_mode=mode, vector_name="dense", sparse_vector_name="sparse")


hybrid = store(RetrievalMode.HYBRID)

# STEP 5 · 문서 7개 (강의 슬라이드의 회사 7곳, 본문은 슬라이드에 일부만 있어 짧게 새로 씀)
from qdrant_hybrid_docs import DOCS  # noqa: E402
ids = hybrid.add_documents([Document(page_content=t, metadata={"source": s}) for s, t in DOCS.items()])
print(f"저장 {len(ids)}건, dense {DIM}차원\n")

# STEP 6 · 검색 비교: dense만 / BM25만 / 하이브리드
modes = {"dense": store(RetrievalMode.DENSE), "BM25": store(RetrievalMode.SPARSE), "hybrid": hybrid}
for q in ["smartphone global", "fastfood global", "와퍼", "러닝화 브랜드"]:
    print(f"🔎 {q}")
    for name, vs in modes.items():
        res = vs.similarity_search_with_score(q, k=4)
        print(f"  {name:6s}: " + " · ".join(f"{d.metadata['source']}({s:.2f})" for d, s in res) if res else f"  {name:6s}: (없음)")
    print()

# 02 · 검색을 Tool로 → Agent
retriever = hybrid.as_retriever(search_kwargs={"k": 5})
tool = StructuredTool.from_function(func=retriever.invoke, name="qdrant_search",
                                    description="질문에 관련된 회사 정보를 Qdrant에서 검색합니다.")
Q = "fastfood global과 유사한 기업을 찾아줘"
for label, prompt in [
    ("강의 그대로", "You are an assistant that uses tools to answer user queries."),
    ("DB에 있는 것만", "You are an assistant that uses tools to answer user queries. 검색 결과에 있는 회사만 답하고, "
                      "검색 결과에 없는 회사는 이름을 대지 마. 각 회사가 왜 맞는지 검색 결과 문장으로 설명해."),
]:
    agent = create_agent(model=build_model(), tools=[tool], system_prompt=prompt)
    st = agent.invoke({"messages": [("user", Q)]})
    print(f"===== Agent ({label}, {MODEL}) · 🙋 {Q}")
    for m in st["messages"]:
        if m.type == "ai" and m.tool_calls:
            print("  🔧", [c["args"] for c in m.tool_calls])
        elif m.type == "tool":
            print("  📦 검색 결과:", [line.split("'source': '")[1].split("'")[0] for line in m.content.split("Document(")[1:]] if "source" in m.content else m.content[:200])
    print("  🤖", st["messages"][-1].text, "\n")
