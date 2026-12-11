// 약관 RAG 검색 대회 제작 과정 발표 PPT (아티팩트 덱과 같은 내용과 디자인)
const pptxgen = require("pptxgenjs");

const INK = "1E2320";
const GROUND = "E9EBE4";
const MUTED = "566059";
const TINT = "DCE0D7";
const COBALT = "1F4FD1";
const HEAD = "Black Han Sans";
const BODY = "IBM Plex Sans KR";
const TOTAL = 12;

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "약관 RAG 검색 대회 제작 과정";

function newSlide(n, notes) {
  const s = pres.addSlide();
  s.background = { color: GROUND };
  s.addText(`${n} / ${TOTAL}`, {
    x: 8.4, y: 5.1, w: 1.0, h: 0.25, fontFace: BODY, fontSize: 10,
    color: MUTED, align: "right", margin: 0, isTextBox: true,
  });
  s.addNotes(notes);
  return s;
}

function title(s, text) {
  s.addText(text, {
    x: 0.6, y: 0.45, w: 8.8, h: 0.8, fontFace: HEAD, fontSize: 30,
    color: INK, margin: 0, valign: "top", isTextBox: true,
  });
}

function bullets(s, items, opts = {}) {
  s.addText(
    items.map((t, i) => ({
      text: t,
      options: { bullet: true, breakLine: i < items.length - 1 },
    })),
    {
      x: opts.x ?? 0.6, y: opts.y ?? 1.5, w: opts.w ?? 8.8, h: opts.h ?? 2.4,
      fontFace: BODY, fontSize: opts.fontSize ?? 16, color: INK,
      paraSpaceAfter: 8, valign: "top", margin: 0, isTextBox: true,
    }
  );
}

function plain(s, text, opts) {
  s.addText(text, {
    x: opts.x, y: opts.y, w: opts.w, h: opts.h, fontFace: BODY,
    fontSize: opts.fontSize ?? 16, color: opts.color ?? MUTED, margin: 0,
    valign: "top", isTextBox: true, bold: opts.bold ?? false,
  });
}

// 제목 + 본문 상자 3개 (배경 틴트)
function boxes3(s, items, y = 2.0, h = 2.2) {
  const w = 2.8;
  const gap = (8.8 - w * 3) / 2;
  items.forEach((it, i) => {
    const x = 0.6 + i * (w + gap);
    s.addShape(pres.shapes.RECTANGLE, {
      x, y, w, h, fill: { color: TINT }, line: { color: TINT },
    });
    plain(s, it.head, { x: x + 0.25, y: y + 0.25, w: w - 0.5, h: 0.5, fontSize: 18, color: INK, bold: true });
    plain(s, it.body, { x: x + 0.25, y: y + 0.85, w: w - 0.5, h: h - 1.05, fontSize: 14, color: INK });
  });
}

function boxes2(s, items, y = 2.0, h = 2.2) {
  const w = 4.2;
  items.forEach((it, i) => {
    const x = 0.6 + i * (w + 0.4);
    s.addShape(pres.shapes.RECTANGLE, {
      x, y, w, h, fill: { color: TINT }, line: { color: TINT },
    });
    plain(s, it.head, { x: x + 0.3, y: y + 0.25, w: w - 0.6, h: 0.5, fontSize: 18, color: INK, bold: true });
    plain(s, it.body, { x: x + 0.3, y: y + 0.85, w: w - 0.6, h: h - 1.05, fontSize: 14, color: INK });
  });
}

function note(s, text, y = 4.45) {
  plain(s, text, { x: 0.6, y, w: 8.8, h: 0.5, fontSize: 14, color: INK });
}

// 1. 표지
{
  const s = newSlide(1, "발표 약 20초. 오늘 발표는 베이스라인 0.532에서 최고 0.969까지 올린 과정이다.");
  plain(s, "약관 RAG 검색 대회", { x: 0.6, y: 0.9, w: 8.8, h: 0.4, fontSize: 18, color: MUTED });
  s.addText("제작 과정", { x: 0.6, y: 1.35, w: 8.8, h: 0.9, fontFace: HEAD, fontSize: 40, color: INK, margin: 0, isTextBox: true });
  s.addText("0.969", { x: 0.6, y: 2.45, w: 6.0, h: 1.6, fontFace: HEAD, fontSize: 110, color: COBALT, margin: 0, isTextBox: true });
  plain(s, "대회 MRR@5. 베이스라인 0.532에서 여섯 단계로 올렸다.", { x: 0.6, y: 4.2, w: 8.8, h: 0.4, fontSize: 16, color: INK });
}

// 2. 과제
{
  const s = newSlide(2, "발표 약 25초. 과제는 약관 PDF에서 질문의 근거 문단을 찾는 것이다. 점수는 대회 사이트 제출 결과 기준이다.");
  title(s, "약관 PDF에서 질문의 근거 문단을 찾는다");
  bullets(s, [
    "대상: 보험 약관 PDF 294쪽, 질문 250개",
    "출력: 질문마다 근거 문단(passage) 최대 5개",
    "정답: 문단이 정답 근거 글자(2-gram)의 70% 이상을 담을 때",
    "특약을 말한 질문은 같은 특약의 조항만 정답",
  ], { h: 1.9, fontSize: 16 });
  boxes3(s, [
    { head: "MRR@5", body: "주 지표. 정답 순위의 역수 평균" },
    { head: "Hit@1", body: "1위가 정답인 질문 비율" },
    { head: "Hit@5", body: "상위 5개 안에 정답이 있는 비율" },
  ], 3.5, 1.6);
}

// 3. 점수 변화 (네이티브 막대 차트)
{
  const s = newSlide(3, "발표 약 30초. 막대는 대회 MRR@5다. 0.532에서 0.969까지 여러 단계를 거쳤다. 마지막 제출의 Hit@1은 0.952, Hit@5는 0.992다.");
  title(s, "베이스라인 0.532에서 0.969까지");
  const labels = [
    "v0 베이스라인", "v1 쪽 단위 청킹", "v2 구조 청킹", "v4 Haiku 순위",
    "후보 40, 원래 순서", "위치 편향 줄이기", "0~3점 채점",
    "TF-IDF 후보 합치기", "TF-IDF 20 + 동점 깨기", "약관 용어 질문 후보 (최고)",
  ];
  const values = [0.532, 0.603, 0.677, 0.889, 0.913, 0.918, 0.931, 0.9375, 0.9463, 0.9693];
  s.addChart(pres.charts.BAR, [{ name: "MRR@5", labels, values }], {
    x: 0.6, y: 1.35, w: 8.8, h: 3.6, barDir: "bar",
    catAxisOrientation: "maxMin",
    chartColors: [INK],
    valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.2,
    valAxisLabelFormatCode: "0.0",
    catAxisLabelFontFace: BODY, valAxisLabelFontFace: BODY,
    catAxisLabelFontSize: 11, valAxisLabelFontSize: 10,
    catAxisLabelColor: INK, valAxisLabelColor: MUTED,
    valGridLine: { color: "B9BFB6", size: 0.5 },
    catGridLine: { style: "none" },
    showValue: true, dataLabelFormatCode: "0.000", dataLabelFontFace: BODY,
    dataLabelFontSize: 10, dataLabelColor: INK, dataLabelPosition: "outEnd",
    showLegend: false, barGapWidthPct: 60,
  });
}

// 4. 1단계 청킹
{
  const s = newSlide(4, "발표 약 25초. 1단계는 검색 방식을 바꾸지 않았다. 문서를 잘게 나누는 방식만 바꿔서 MRR@5가 0.603에서 0.677로 올랐다.");
  title(s, "쪽 단위 500자에서 조 단위 청크로");
  boxes3(s, [
    { head: "파싱", body: "Docling으로 변환. 목차, 간지, 빈 쪽 제거. 표는 행 단위 텍스트로" },
    { head: "청킹", body: "조 단위, 500자 이하. 150자 미만은 앞뒤와 합침" },
    { head: "메타데이터", body: "관, 조항, 특약명을 청크에 붙이고 BM25 검색어에도 넣음" },
  ], 1.6, 2.4);
  note(s, "MRR@5가 0.603에서 0.677로 올랐다. 중복 문단은 건너뛰도록 했다.", 4.35);
}

// 5. 2단계 검색
{
  const s = newSlide(5, "발표 약 25초. 벡터와 BM25 두 검색을 RRF로 합친다. 이 단계의 상위 10개가 다음 단계의 후보다.");
  title(s, "두 검색을 순위로 합친다");
  boxes3(s, [
    { head: "벡터 검색", body: "multilingual-e5-small. 청크 머리말(특약, 조항)을 포함해 임베딩. 상위 20" },
    { head: "BM25 검색", body: "kiwipiepy로 내용어를 뽑아 검색. 조항과 특약명도 포함. 상위 20" },
    { head: "RRF 합치기", body: "순위 역수 합 (k=60). 상위 10을 다음 단계 후보로 씀" },
  ], 1.6, 2.4);
  note(s, "검색만으로는 정답을 1위에 올리기 어려워서, 뒤의 단계에서 후보를 다시 고른다.", 4.35);
}

// 6. 3단계 Haiku 순위
{
  const s = newSlide(6, "발표 약 25초. 후보 20개를 Haiku가 질문과 함께 읽고 순위를 매겼다. 후보를 40개로 늘리자 MRR@5가 0.913이 됐다. 후보 30은 40보다 낮아 채택하지 않았다.");
  title(s, "검색 순위 대신 모델이 고른다");
  bullets(s, [
    "후보 20개를 Haiku가 질문과 함께 읽고 순위를 매김 (v4 블렌드, MRR@5 0.889)",
    "후보 수를 40으로 늘리고 원래 순서로 채점 (MRR@5 0.913)",
    "후보 30(MRR@5 0.904)은 후보 40보다 낮아 채택하지 않음",
  ], { y: 1.5, h: 2.0, fontSize: 18 });
  note(s, "후보가 많을수록 정답이 포함될 확률은 높아지지만, 채점 한 번에 들어가는 문단도 많아진다.", 4.2);
}

// 7. 4단계 위치 편향
{
  const s = newSlide(7, "발표 약 25초. 모델은 앞쪽 문단을 선호하는 위치 편향이 있었다. 순서를 뒤집어 두 번 채점하고, 0~3점으로 점수를 매기자 Hit@1이 0.888에서 0.916으로 올랐다.");
  title(s, "순서를 뒤집어 두 번 채점하고, 0~3점으로 매긴다");
  boxes2(s, [
    { head: "순서 뒤집기 합치기", body: "원래 순서와 뒤집은 순서로 각각 채점해 합침. MRR@5 0.918" },
    { head: "0~3점 채점", body: "문단마다 점수를 매기고 상위 10을 순위로 정리. MRR@5 0.931" },
  ], 1.6, 2.2);
  note(s, "Hit@1이 0.888에서 0.916으로 올랐다. 로컬 평가에서는 차이가 1~2문항이었다.", 4.2);
}

// 8. 5단계 후보 합치기
{
  const s = newSlide(8, "발표 약 25초. TF-IDF 상위 후보를 더하고, 최고 점수가 같은 문단은 원래 순서와 뒤집은 순서로 다시 순위를 매겼다. 세 지표 모두 올랐다.");
  title(s, "TF-IDF 후보를 더하고, 같은 점수는 순위로 가른다");
  boxes3(s, [
    { head: "후보 합치기", body: "RRF 상위 10과 TF-IDF 상위 20을 합침. MRR@5 0.9375" },
    { head: "동점 깨기", body: "최고 점수 동점 문단을 원래 순서와 뒤집은 순서로 다시 순위 매김. MRR@5 0.9403" },
    { head: "TF-IDF 20", body: "후보 합치기에서 TF-IDF를 상위 20으로 늘림. MRR@5 0.9463" },
  ], 1.6, 2.4);
  note(s, "다만 외부 평가셋의 라벨 후보가 TF-IDF에서 나와 이 단계의 외부 점수는 위로 치우쳤다.", 4.35);
}

// 9. 6단계 Hit@5 개선
{
  const s = newSlide(9, "발표 약 25초. 최고 점수가 2 이하인 문항 9개를 진단했다. 약관 용어 질문 후보를 더하고 독립 평가셋으로 재현율을 확인했다. 최종 MRR@5는 0.9693으로 이 단계에서 가장 크게 올랐다.");
  title(s, "놓친 정답을 찾는 세 가지 방법");
  boxes3(s, [
    { head: "진단", body: "최고 점수 2 이하인 문항 9개를 골라 원인을 봄" },
    { head: "약관 용어 질문", body: "고객 말투 질문을 약관 용어로 바꿔 벡터·BM25 상위 10을 추가" },
    { head: "독립 평가셋 2", body: "정책 청크 150개로 질문을 만들어 재현율 0.947에서 0.993으로" },
  ], 1.6, 2.4);
  note(s, "대회 점수: MRR@5 0.9693, Hit@1 0.952, Hit@5 0.992. 평가셋 2는 완전히 독립은 아니다.", 4.35);
}

// 10. 평가의 한계
{
  const s = newSlide(10, "발표 약 20초. 로컬 점수가 대회 점수보다 높게 나온 이유를 설명한다. 그래서 최종 판단은 대회 점수로만 했다.");
  title(s, "로컬 점수는 대회 점수보다 높게 나왔다");
  bullets(s, [
    "v4 블렌드: 로컬 60문항 0.978, 대회 0.889 (차이 약 0.09)",
    "외부 평가셋 라벨이 TF-IDF 후보에서 만들어져 합치기 단계가 위로 치우침",
    "대회 제출은 이름당 하루 5회 한도라 비교할 기회가 적음",
  ], { y: 1.5, h: 2.0, fontSize: 18 });
  note(s, "그래서 최종 판단은 대회 점수로만 했다. 로컬 점수는 방향을 잡는 용도로만 썼다.", 4.2);
}

// 11. 진행 중 실험
{
  const s = newSlide(11, "발표 약 20초. 정렬 변형 비교가 진행 중이다. 결과가 나오기 전에는 제출 파일을 바꾸지 않는다. 발표 시점에 결과가 있으면 수치로 바꾼다.");
  title(s, "후보 정렬 변형 비교 (평가셋 2)");
  bullets(s, [
    "변형: 0~10점 채점(z10), 상위 3개만 순위(top3), 둘 다(z10top3)",
    "기준: 현재 방식 MRR@5 0.909, Hit@1 0.880, Hit@5 0.953 (평가셋 2, 150문항)",
    "결과가 나오기 전에는 제출 파일을 바꾸지 않음",
  ], { y: 1.5, h: 2.0, fontSize: 18 });
  note(s, "대회 제출 파일은 약관 용어 질문 후보를 넣은 rw_template.json이다.", 4.2);
}

// 12. 정리
{
  const s = newSlide(12, "발표 약 20초. 마무리. 문서를 나누는 방식과 모델의 후보 재정렬이 가장 큰 개선이었다. 질문을 받는다.");
  title(s, "배운 점");
  bullets(s, [
    "문서를 어떻게 자르느냐가 검색 점수의 기반이다 (v0에서 v2까지 +0.145)",
    "후보를 모델이 다시 고르는 단계가 가장 크게 올랐다 (v2에서 v4까지 +0.212)",
    "순서 편향과 동점은 작은 수정으로 점수를 올릴 수 있다",
    "로컬 점수보다 대회 점수를 기준으로 판단해야 한다",
  ], { y: 1.5, h: 2.8, fontSize: 18 });
}

pres.writeFile({ fileName: "RAG_제작과정_발표.pptx" }).then((f) => console.log("written:", f));
