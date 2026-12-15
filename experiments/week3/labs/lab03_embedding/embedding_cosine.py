"""3강 실습 03 · 벡터 임베딩과 코사인 유사도 (강의 lecture/02_vector_embedding_cosine_similarity.ipynb).

강의는 OpenRouter의 OpenAI 임베딩 3개(ada, 3-small, 3-large)를 비교한다. 키가 만료돼 이 PC에 받아 둔
로컬 임베딩 모델 3개로 같은 순서를 밟는다(API 호출 없음):
  e5-small(multilingual-e5-small, 384차원) · KURE-v1(한국어, 1024차원) · BGE-m3-ko(1024차원)
실행: venv/bin/python experiments/week3/labs/lab03_embedding/embedding_cosine.py
"""
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402
from sklearn.manifold import TSNE  # noqa: E402
from sklearn.metrics.pairwise import cosine_similarity  # noqa: E402

OUT = Path(__file__).parent
from matplotlib import font_manager as fm
fm.fontManager.addfont("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc")
plt.rcParams["font.family"] = fm.FontProperties(fname="/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc").get_name()
plt.rcParams["axes.unicode_minus"] = False

MODELS = {
    "e5-small": ("intfloat/multilingual-e5-small", "query: "),
    "KURE-v1": ("nlpai-lab/KURE-v1", ""),
    "BGE-m3-ko": ("dragonkue/BGE-m3-ko", ""),
}


def length(v):
    return math.sqrt(sum(v * v))


def cosine_similarity1(v1, v2):  # 강의의 직접 구현
    if len(v1) != len(v2):
        return math.nan
    d = length(v1) * length(v2)
    return math.nan if d == 0 else sum(v1 * v2) / d


DOCS = [
    ("AI 반도체 투자 확대", 0, "국내 기업이 AI 반도체 경쟁력 강화를 위해 대규모 시설 투자와 연구개발 확대 계획을 내놨다."),
    ("GPU 인프라 추가 공급", 0, "정부와 업계가 연구자와 산업계를 대상으로 GPU와 AI 컴퓨팅 자원을 추가 공급하는 방안을 추진하고 있다."),
    ("벚꽃축제 일정 조정", 1, "올해는 개화 시기 변동성이 커지면서 여러 지방자치단체가 벚꽃축제 기간을 늘리거나 일정을 조정하고 있다."),
    ("정읍 벚꽃축제 개막", 1, "정읍에서는 다음 달 초 벚꽃축제가 열리며 공연과 지역 먹거리, 체험형 부스가 함께 운영될 예정이다."),
    ("커피업계 음식 메뉴 확대", 2, "저가 커피 시장 경쟁이 치열해지면서 커피 브랜드들이 치킨과 떡볶이 같은 음식 메뉴를 강화하고 있다."),
    ("버터떡 디저트 인기", 2, "버터떡 계열 디저트가 인기를 끌면서 카페와 베이커리 업계가 관련 제품 출시를 늘리고 있다."),
    ("브뤼셀 K문학 전시", 3, "브뤼셀에서 한국 문학 작품들을 직접 펼쳐 읽을 수 있는 전시가 열리며 해외 독자 관심을 끌고 있다."),
    ("전주 올해의 책 선정", 3, "전주시는 시민 선호도 조사를 반영해 어린이와 청소년, 일반 부문 올해의 책을 선정했다."),
    ("웹망원경 행성 형성 관측", 4, "국내 연구진이 제임스 웹 우주망원경을 활용해 행성 형성과 관련된 규산염 생성 과정을 관측했다."),
    ("아르테미스 달 궤도비행 준비", 4, "NASA의 유인 달 궤도비행 임무가 추진되면서 차세대 달 탐사 계획에 대한 관심이 높아지고 있다."),
    ("WBC 한국 대표팀 출전", 5, "한국 야구대표팀이 월드베이스볼클래식 개막을 앞두고 평가전을 치르며 본선 준비를 이어가고 있다."),
    ("8강 도전 기대감", 5, "대표팀은 체코와 일본, 대만, 호주를 상대로 조별리그를 치르며 오랜만의 8강 진출에 도전한다."),
]
S1, S2 = "안녕하세요! 오늘은 날씨가 참 좋네요", "안녕하세요! 날씨가 좋다니 기쁘네요."

fig, axes = plt.subplots(1, len(MODELS), figsize=(6 * len(MODELS), 5))
summary = []
for ax, (name, (hf, prefix)) in zip(axes, MODELS.items()):
    m = SentenceTransformer(hf, device="cpu")
    v1, v2 = m.encode([prefix + S1, prefix + S2])
    print(f"\n=== {name} ({hf}) · {len(v1)}차원 · 길이 {length(v1):.3f}")
    print(f"인사말 두 문장 코사인: 직접 구현 {cosine_similarity1(v1, v2):.4f} · sklearn {cosine_similarity([v1], [v2])[0, 0]:.4f}")
    E = m.encode([prefix + t for _, _, t in DOCS])
    sims = cosine_similarity(E)
    print(f"'{DOCS[0][0]}'와의 유사도:")
    for (title, _, _), s in sorted(zip(DOCS, sims[0]), key=lambda x: -x[1]):
        print(f"  {s:.2f} : {title}")
    labels = np.array([d[1] for d in DOCS])
    same = sims[labels[:, None] == labels[None, :]]
    same = same[same < 0.9999]
    diff = sims[labels[:, None] != labels[None, :]]
    # 각 문서의 가장 가까운 이웃이 같은 주제인가
    nn = [(labels[i] == labels[np.argsort(-sims[i])[1]]) for i in range(len(DOCS))]
    summary.append((name, len(v1), cosine_similarity1(v1, v2), same.mean(), diff.mean(), sum(nn)))
    R = TSNE(n_components=2, random_state=42, perplexity=2).fit_transform(E)
    sc = ax.scatter(R[:, 0], R[:, 1], c=labels, cmap="plasma", s=80)
    for i, (title, _, _) in enumerate(DOCS):
        ax.text(R[i, 0] + 0.3, R[i, 1], title, fontsize=8)
    ax.set_title(f"{name} t-SNE")

fig.tight_layout(); fig.savefig(OUT / "tsne.png", dpi=110)
print("\n모델 | 차원 | 인사말 코사인 | 같은 주제 평균 | 다른 주제 평균 | 차이 | 가장 가까운 문서가 같은 주제(12개 중)")
for n, d, g, s, df, nn in summary:
    print(f"{n} | {d} | {g:.3f} | {s:.3f} | {df:.3f} | {s - df:.3f} | {nn}")
