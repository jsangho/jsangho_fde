"""실습 08 덧붙임 · 한국어에서 BM25가 왜 비는지, 형태소로 나누면 어떻게 되는지 (LLM 호출 없음).

Qdrant/bm25는 공백·문장부호로 자르고 영어 어간 처리만 한다. 한국어는 조사가 붙어 '와퍼로', '러닝화와'처럼
한 덩어리가 되므로 검색어 '와퍼', '러닝화'와 단어가 일치하지 않는다. 문서와 검색어를 Kiwi로 형태소로 나눈 뒤
BM25에 넣으면(KiwiBM25) 일치가 생긴다. 같은 dense(KURE-v1)로 하이브리드를 다시 비교한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kiwipiepy import Kiwi  # noqa: E402
from langchain_core.documents import Document  # noqa: E402
from langchain_huggingface import HuggingFaceEmbeddings  # noqa: E402
from langchain_qdrant import FastEmbedSparse, QdrantVectorStore, RetrievalMode  # noqa: E402
from langchain_qdrant.sparse_embeddings import SparseEmbeddings, SparseVector  # noqa: E402
from qdrant_client import QdrantClient  # noqa: E402
from qdrant_client.models import Distance, SparseVectorParams, VectorParams  # noqa: E402

kiwi = Kiwi()
KEEP = ("NN", "VV", "VA", "SL", "SN", "XR")  # 명사·동사·형용사 어간·영어·숫자·어근만


def morphs(text):
    return " ".join(t.form for t in kiwi.tokenize(text) if t.tag.startswith(KEEP))


class KiwiBM25(SparseEmbeddings):
    def __init__(self):
        self.inner = FastEmbedSparse(model_name="Qdrant/bm25")

    def embed_documents(self, texts):
        return self.inner.embed_documents([morphs(t) for t in texts])

    def embed_query(self, text):
        return self.inner.embed_query(morphs(text))


from qdrant_hybrid_docs import DOCS  # noqa: E402

dense = HuggingFaceEmbeddings(model_name="nlpai-lab/KURE-v1", model_kwargs={"device": "cpu"})
client = QdrantClient(":memory:")
print("예: ", DOCS["버거킹"], "\n →", morphs(DOCS["버거킹"]), "\n")
for name, sp in [("기본 BM25", FastEmbedSparse(model_name="Qdrant/bm25")), ("Kiwi BM25", KiwiBM25())]:
    col = name.replace(" ", "_")
    client.create_collection(col, vectors_config={"dense": VectorParams(size=1024, distance=Distance.COSINE)},
                             sparse_vectors_config={"sparse": SparseVectorParams()})
    mk = lambda m: QdrantVectorStore(client=client, collection_name=col, embedding=dense, sparse_embedding=sp,  # noqa: E731
                                     retrieval_mode=m, vector_name="dense", sparse_vector_name="sparse")
    mk(RetrievalMode.HYBRID).add_documents([Document(page_content=t, metadata={"source": s}) for s, t in DOCS.items()])
    print(f"===== {name}")
    for q in ["와퍼", "러닝화 브랜드", "OLED TV 수출", "감자튀김 파는 곳"]:
        for mode in (RetrievalMode.SPARSE, RetrievalMode.HYBRID):
            res = mk(mode).similarity_search_with_score(q, k=3)
            print(f"  {q:10s} {mode.value:6s}: " + (" · ".join(f"{d.metadata['source']}({s:.2f})" for d, s in res) or "(없음)"))
    print()
