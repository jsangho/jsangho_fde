# 원인 재분석: dev_v3

## 정답 개체의 라벨 일관성 (train 최빈 유형과 비교)
- dev 정답 개체 498건 중 train에서 같은 표면 문자열이 없는 것: 203건
- 같은 문자열이 train에 있는데 최빈 유형이 정답과 다른 것: 60건 (20.3% of seen)

## 오류 원인 분류
| 종류 | 원인 | 건수 |
|---|---|---|
| 경계 | 학습 데이터가 정답 경계 지지 | 25 |
| 경계 | 근거 없음 (train에 두 표현 모두 없음) | 24 |
| 경계 | 라벨 불일치 의심 (train은 예측 경계 쪽) | 12 |
| 경계 | 근거 없음 (동률) | 1 |
| 놓침 | 예측 없음 | 12 |
| 유형 | 근거 없음 (train에 없음) | 37 |
| 유형 | 학습 데이터가 정답 지지 | 22 |
| 유형 | 라벨 불일치 의심 (train은 예측 유형 쪽) | 20 |
| 유형 | 근거 없음 (동률) | 9 |
| 잘못 냄 | 정답에 겹치는 개체 없음 | 38 |

## 예시: 경계 / 근거 없음 (train에 두 표현 모두 없음)
- 정답 'Article 155 of the Spanish Constitution' / 예측 'Spanish Constitution' : 정답 other-law
- 정답 'Basic Sciences at Norris Cotton Cancer Center' / 예측 'Norris Cotton Cancer Center' : 정답 organization-other
- 정답 'MV `` Derbyshire ''' / 예측 'MV `` Derbyshire' : 정답 product-ship
- 정답 'RMS `` Baltic ''' / 예측 'RMS `` Baltic' : 정답 product-ship
- 정답 'Paschal I' / 예측 'Pope Paschal I' : 정답 person-other
- 정답 'Pudentiana' / 예측 'Saints Praxedes and Pudentiana' : 정답 person-other

## 예시: 유형 / 라벨 불일치 의심 (train은 예측 유형 쪽)
- Kidsgrove : 정답 organization-sportsteam / 예측 location-GPE
- FÁS : 정답 product-car / 예측 organization-government/governmentagency
- Nardelli : 정답 product-car / 예측 person-other
- Iceland : 정답 location-island / 예측 location-GPE
- QMJHL : 정답 organization-sportsteam / 예측 organization-sportsleague
- Chinatown : 정답 location-other / 예측 location-GPE

## 예시: 경계 / 학습 데이터가 정답 경계 지지
- 정답 'U.S .' / 예측 'U.S . Government' : 정답 location-GPE
- 정답 'RMS `` Titanic ''' / 예측 'RMS `` Titanic' : 정답 product-ship
- 정답 'HMHS `` Britannic ''' / 예측 'HMHS `` Britannic' : 정답 product-ship
- 정답 'RMS `` Lusitania ''' / 예측 'RMS `` Lusitania' : 정답 product-ship
- 정답 'Greek' / 예측 'Ancient Greek' : 정답 location-GPE
- 정답 'Africa' / 예측 'East Africa' : 정답 location-GPE

## 예시: 경계 / 라벨 불일치 의심 (train은 예측 경계 쪽)
- 정답 'Columbia game' / 예측 'Columbia' : 정답 organization-sportsteam
- 정답 'Twelfth Night in the Provost 's garden' / 예측 'Twelfth Night' : 정답 art-broadcastprogram
- 정답 ''63–'71 Ford Thunderbird' / 예측 'Ford Thunderbird' : 정답 product-car
- 정답 ''61–'69 Lincoln Continental' / 예측 'Lincoln Continental' : 정답 product-car
- 정답 'Europe ,' / 예측 'Europe' : 정답 location-GPE
- 정답 'Honorary Doctorate in Science' / 예측 'Honorary Doctorate' : 정답 other-educationaldegree

## 예시: 유형 / 근거 없음 (train에 없음)
- Raftsund Bridge : 정답 building-other / 예측 location-road/railway/highway/transit
- St. Peter Cathedral Vicariate : 정답 building-other / 예측 organization-religion
- Envi Adventures : 정답 person-other / 예측 organization-company
- lactobacillus : 정답 other-biologything / 예측 other-livingthing
- Mary Coughlan : 정답 person-other / 예측 person-politician
- Kaogongji : 정답 building-other / 예측 art-writtenart

## 예시: 잘못 냄 / 정답에 겹치는 개체 없음
- Billboard : 예측 organization-media/newspaper
- Republic Day : 예측 event-other
- Lakes : 예측 location-bodiesofwater
- XAF : 예측 other-currency
- Enterprise , Trade and Employment : 예측 organization-government/governmentagency
- Comptroller and Auditor General : 예측 organization-government/governmentagency

## 예시: 유형 / 학습 데이터가 정답 지지
- Jonathan Bate : 정답 person-director / 예측 person-scholar
- Wagoner : 정답 product-car / 예측 person-other
- Surgaci : 정답 person-other / 예측 person-politician
- Dynamite Jack Evans : 정답 person-other / 예측 person-athlete
- Sharpe : 정답 person-other / 예측 person-athlete
- Crimthann : 정답 person-politician / 예측 person-other

## 예시: 경계 / 근거 없음 (동률)
- 정답 'The Tempest on the lake' / 예측 'The Tempest' : 정답 art-broadcastprogram

## 예시: 유형 / 근거 없음 (동률)
- Tenerife Top Training Center : 정답 organization-education / 예측 building-sportsfacility
- Ramanuja : 정답 person-other / 예측 person-scholar
- Jonathan Edwards : 정답 person-other / 예측 person-scholar
- WWWF : 정답 organization-company / 예측 organization-sportsleague
- WWWF : 정답 organization-company / 예측 organization-sportsleague
- Karin : 정답 person-politician / 예측 person-other

