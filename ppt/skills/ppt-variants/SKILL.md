---
name: ppt-variants
description: 발표 장표의 핵심 장면마다 서로 전혀 다른 디자인 시안 3개(인포그래픽 포함)를 만들고, 실제로 찍어서 한 장에 모아 보여 주고 고르게 한다. "디자인 여러 개", "시안", "인포그래픽", "디자인이 다 비슷해", "성의 없어 보여" 요청에 쓴다. ppt/ 폴더 흐름의 2단계.
---

# 장면별 디자인 시안 3개

아웃라인(`ppt/decks/<이름>/outline.md`)이 승인된 뒤에 쓴다. 장면마다 시안 3개를 만들어 찍고, 사용자가 고르면 그 방향으로 장표를 만든다.

## 순서

1. **장면 고르기**: 아웃라인에서 시안이 필요한 장면을 3~5개 고른다(표지, 구조도, 핵심 숫자, 전환점, 마무리). 나머지는 고른 방향을 따른다.
2. **방향 고르기**: `ppt/styles.md`에서 서로 가장 먼 3개를 고른다. 레이아웃 모티프가 달라야 한다(색만 다른 것은 안 됨). 숫자가 주인공이면 하나는 7번(인포그래픽)으로.
   - 처음 디자인 방향을 잡을 때는 `frontend-design` 스킬, 차트·숫자 카드는 `dataviz` 스킬을 먼저 읽는다.
3. **만들기**: 먼저 `ppt/layouts/`의 틀 13장에서 장면에 맞는 틀을 고르고, 테마(`ppt/themes/`)를 입혀 시작한다. 같은 틀에 테마만 바꾼 것 3개는 시안이 아니다: 틀(배치)과 테마를 함께 바꾼다(예: 09-hub+blueprint / 05-stats+infographic / 03-statement+poster).
   - 빠른 비교: `venv/bin/python ppt/tools/theme.py gallery --theme a,b,c --layout x,y out/`
   - 직접 만든 장: `ppt/decks/<이름>/design/variants/<장면>-a.html`(`<section>` 하나, base.css 클래스 사용) → `theme.py render <파일> <테마> out.png`
   - 화면 캡처가 들어가면 `frame.py`로 틀·강조·핀·모자이크를 입힌 그림을 쓴다.
   - 아이콘: `python3 ppt/tools/icon.py find <말>` → `icon.py svg <이름> --size 64 --color "#..."`로 SVG를 바로 넣는다.
   - 글꼴: `ppt/assets/fonts`에 있는 것(Noto Sans KR, Noto Serif KR, Black Han Sans, Do Hyeon, JetBrains Mono).
   - 그림·사진: 직접 그린 SVG를 먼저. 사진이 꼭 필요하면 출처·라이선스를 `design/CREDITS.md`에.
   - 숫자는 아웃라인의 근거 있는 값만.
4. **찍고 검사**: `python3 ppt/tools/deck_shots.py ppt/decks/<이름>/design/variants ppt/decks/<이름>/design/shots --plain --cols 3`
   - `report.txt`에 넘침이 있으면 고치고 다시 찍는다. 찍은 그림을 직접 열어 보고(Read) 어색한 곳도 고친다.
5. **보여 주고 고르기**: `design/shots/sheet.png` 경로와 시안마다 한 줄 설명(방향 이름, 무엇이 다른지)을 주고 사용자가 고르게 한다. 섞기("a의 색 + c의 배치")도 받는다.
6. **적용**: 고른 방향을 `design/DIRECTION.md`에 적고(글꼴, 색, 모티프), 전체 장표를 그 방향으로 만든다. 다 만든 뒤 `deck_shots.py`로 전체를 다시 찍어 검사한다.

## 외부 도구
- `superdesign` 스킬은 여러 모델로 시안을 만들고 이미지도 생성하지만 **외부 서비스**다(내용이 밖으로 나가고 비용이 들 수 있음). 쓰기 전에 사용자에게 한 번 묻는다.
- frontend-slides 등 외부 플러그인은 사용자가 설치했을 때만 쓴다.

## 규칙
- 시안 3개가 서로 비슷하면 실패다. 한 장에 모아 봤을 때 바로 구별되어야 한다.
- 사용자에게 답할 때는 한국어로. 그림 파일은 전체 경로로 알려 준다.
