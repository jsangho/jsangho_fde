# dev_v3 정답에 없는 예측 38건 검토

검토 기준: 해당 span이 문장 안에서 실제 개체로 볼 만한지 판단했다.
- **누락 의심**: 개체로 볼 만하고 정답에 빠진 것으로 보임 (정답 누락 가능성)
- **모델 오류**: 일반명사이거나 개체가 아님
- **애매**: 개체 여부나 유형이 판단하기 어려움

검토자는 Claude(모델)이다. 사람 주석자의 판단이 아니므로 샘플 확인이 필요하다.

| # | id | 예측 span | 예측 유형 | 판정 | 근거 |
|---|---|---|---|---|---|
| 1 | 9115 | Billboard | organization-media/newspaper | 애매 | 차트 이름, 매체로 볼지 애매 |
| 2 | 5231 | Republic Day | event-other | 누락 의심 | 행사 이름 |
| 3 | 7055 | Lakes | location-bodiesofwater | 애매 | "the Lakes"가 특정 지역인지 불분명 |
| 4 | 8667 | XAF | other-currency | 누락 의심 | 통화 코드 |
| 5 | 4090 | Enterprise, Trade and Employment | organization-government | 누락 의심 | 정부 부처 명칭 |
| 6 | 4090 | Comptroller and Auditor General | organization-government | 누락 의심 | 정부 기관 명칭 |
| 7 | 18089 | Spaniards | location-GPE | 애매 | 복수 국적 명사 |
| 8 | 2279 | Shinto Directive | other-law | 누락 의심 | 특정 문서 이름 |
| 9 | 2614 | Magnetite | other-chemicalthing | 누락 의심 | 광물 이름 |
| 10 | 3309 | Americas | location-other | 누락 의심 | 지역 이름 |
| 11 | 3309 | Far East | location-other | 누락 의심 | 지역 이름 |
| 12 | 2339 | Uncle 7 | art-film | 누락 의심 | 영화 제목 |
| 13 | 10626 | Constitution of Atomic Nuclei and Radioactivity | art-writtenart | 누락 의심 | 저서 제목 |
| 14 | 2168 | Associate Degree | other-educationaldegree | 애매 | 학위 종류, 고유명사인지 불분명 |
| 15 | 17661 | Republicans | organization-politicalparty | 누락 의심 | 정당 이름 |
| 16 | 16171 | A29 autoroute | location-road | 누락 의심 | 도로 이름 |
| 17 | 18128 | Latinos | location-GPE | 애매 | 복수 민족 명사 |
| 18 | 18128 | African Americans | location-GPE | 애매 | 복수 민족 명사 |
| 19 | 9617 | thoracic outlet syndrome | other-disease | 누락 의심 | 질병 이름 |
| 20 | 9779 | Lost Kennywood | location-park | 누락 의심 | 공원 내 구역 이름 |
| 21 | 6517 | Wilk | person-artist/author | 누락 의심 | 사람 이름 (성만 나옴) |
| 22 | 17378 | Barge | product-ship | 애매 | "the Barge"가 특정 배 이름인지 일반명사인지 불분명 |
| 23 | 18 | 1984 presidential election | event-election | 누락 의심 | 선거 이름 |
| 24 | 638 | Western Province | location-GPE | 누락 의심 | 행정구역 이름 |
| 25 | 3665 | The Action of 11–12 December 1917 | event-attack | 누락 의심 | 특정 전투 이름 |
| 26 | 2580 | Low Countries | location-GPE | 누락 의심 | 지역 이름 |
| 27 | 16959 | Germany | location-GPE | 누락 의심 | 국가 이름 (정답에 겹치는 span 없음) |
| 28 | 7362 | Epaminondas | person-politician | 누락 의심 | 사람 이름 (유형은 애매) |
| 29 | 7540 | Eastern Bloc | location-GPE | 애매 | 정치 블록, 유형 판단 어려움 |
| 30 | 7540 | Mig-17 | product-airplane | 누락 의심 | 항공기 모델 |
| 31 | 7216 | City of Truro | product-train | 누락 의심 | 기관차 이름 |
| 32 | 1929 | Heathcote | person-scholar | 누락 의심 | 사람 이름 |
| 33 | 7501 | Horus | other-god | 누락 의심 | 신 이름 |
| 34 | 16847 | Disney Fantasy | product-ship | 누락 의심 | 선박 이름 |
| 35 | 7798 | Cham script | other-language | 누락 의심 | 문자 체계 이름 |
| 36 | 15906 | 178th | organization-government | 누락 의심 | 부대 이름 |
| 37 | 18711 | water | other-chemicalthing | 모델 오류 | 일반명사 |
| 38 | 7962 | pointillism | art-other | 애매 | 화법 이름, 소문자 일반명사 |

## 요약
- 누락 의심: 28건 (74%)
- 애매: 9건 (24%)
- 모델 오류: 1건 (3%)

## 해석
- 정답에서 빠졌지만 개체로 볼 만한 것이 대부분이다. 이 경우 모델은 맞게 찾았는데 점수에서는 틀린 것으로 처리된다.
- 누락 의심 28건을 정답에 추가해 다시 계산하면(v3 기준 tp 336 → 364, fp 189 → 161, fn 162 유지) exact micro-F1은 약 0.657에서 약 0.69로 오른다. 정밀도 0.64 → 0.69, 재현율 0.675 → 0.69.
- 그래도 0.90에는 훨씬 못 미친다. 남은 격차는 유형과 경계 오류, 그리고 정답 누락 이외의 FN(162건)에서 나온다.
- 결론: 정답 누락이 점수를 크게 깎고 있지만, 이것만으로 목표 0.90을 달성할 수는 없다.
