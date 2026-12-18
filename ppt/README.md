# ppt: 코드 프로젝트 → 발표 장표

코드 프로젝트를 읽고 기승전결 아웃라인을 만들고, 장면마다 서로 다른 디자인 시안을 골라, 장표와 .pptx로 만드는 작업 폴더.
새 PC에서는 먼저 `bash ppt/tools/setup.sh` (글꼴·아이콘 받기).

## 흐름

1. **구조** `/code-to-outline <프로젝트 폴더>` → `decks/<이름>/outline.md` (기·승·전·결, 근거 있는 숫자만). 승인 받고 다음으로.
2. **시안** `/ppt-variants` → 핵심 장면마다 `styles.md`에서 서로 먼 방향 3개로 시안을 만들고, 찍어서 한 장에 모아 고른다.
3. **장표** 고른 방향(`design/DIRECTION.md`)으로 전체를 만든다. 기본은 Claude 슬라이드 아티팩트(링크 공유, PDF).
4. **검사** `deck_shots.py`로 모든 장을 찍고 넘침을 검사한 뒤, 찍은 그림을 직접 보고 고친다.
5. **최종 파일** 제출용 .pptx가 필요하면 pptx 스킬로 `decks/<이름>/export/`.

## 디자인 (`ppt/themes/`, `ppt/layouts/`)

- **테마 8개**: editorial(편집), control(관제실), poster(포스터), blueprint(설계도), swiss(스위스), warm(손글씨), infographic(인포그래픽), cinema(영화). 색·글꼴뿐 아니라 상자 모양·숫자·아이콘 모양까지 다르다. 공통 틀은 `themes/base.css`.
- **새 테마**: 브랜드 색 하나로 만들기 `theme.py new 이름 --from "#0E7C66" --font serif|sans|poster|round --shape soft|round|square|line [--dark]`
- **레이아웃 틀 13장**: 표지, 단락 시작, 한 문장 주장, 큰 숫자, 숫자 카드 3개, 전후 비교, 타임라인, 순서 단계, 허브 구조도, 화면 캡처+설명, 인용, 표, 마무리(QR). 예시 내용은 Afterbell.
- **배경 장식**(section에 클래스): `bg-grid` `bg-dots` `bg-lines` `bg-glow` `bg-mesh` `bg-split` `bg-band` `bg-noise` `bg-vignette`, 장 종류 `alt` `dark` `accent`
- **부품**: `card`(tint·solid·line), `chip`, `icon`, `num`(xl), `meter`, `flow`, `timeline`, `vs`, `quote`, `tbl`, 장표 안 캡처 틀 `browser` `phone` + `mark` `pin` `blur`
- **미리보기**: `theme.py gallery --layout 01-cover ppt/gallery/covers` (한 틀 × 테마 8개), `--theme warm` (한 테마 × 틀 13장). 모아 둔 것: `ppt/gallery/`
- **아티팩트에 쓰기**: `theme.py build <테마> deck.css` → 슬라이드 아티팩트의 `project/deck.css`로. 레이아웃 HTML의 `<section>`을 `project/slides/<id>.html`로.

## 도구 (`ppt/tools/`)

| 도구 | 하는 일 | 예 |
|---|---|---|
| `shot.py` | 주소나 HTML을 PNG로 찍기 (설치된 headless 크롬) | `python3 ppt/tools/shot.py http://127.0.0.1:8090/console out.png` · `--full` 세로 전체 |
| `deck_shots.py` | 장표 전체를 한 장씩 찍고 **넘침 검사**(`report.txt`) + 모아 보기(`sheet.png`) | `python3 ppt/tools/deck_shots.py decks/x/design/project decks/x/design/shots` · 시안 폴더는 `--plain` |
| `sheet.py` | 여러 그림을 이름표 붙여 한 장으로 | `python3 ppt/tools/sheet.py out.png a.png b.png --cols 3` |
| `icon.py` | 아이콘 찾기·SVG 꺼내기·미리보기·HTML에 넣기 (한국어 검색어 일부 지원) | `icon.py find 배달` · `icon.py svg truck --size 64 --color "#C2410C"` · `icon.py inline slide.html` |
| `record.py` | **시연 백업 영상**: 조작 순서(json)대로 브라우저를 움직이며 녹화 → .webm + .gif. 로그인은 `PPT_AUTH` 환경변수 | `venv/bin/python ppt/tools/record.py steps.json export/demo` |
| `talk.py` | **발표 시간·대본**: 장별 노트 글자 수로 시간(분당 280자), 목표 초과 경고, 대본 .md | `python3 ppt/tools/talk.py <project> --minutes 15 --extra demo=120 --script export/script.md` |
| `chart.py` | **데이터 → 차트 SVG** (막대·선, dataviz 규칙: 축 하나, 계열 3개까지, 정해진 색 순서) | `python3 ppt/tools/chart.py data.csv out.svg --kind bar --x 장애 --y 고객수 --unit 명` |
| `pdf.py` | **PDF 한 파일** (한 장 = 한 쪽). `--notes`면 쪽마다 아래에 발표 노트 | `venv/bin/python ppt/tools/pdf.py <project> export/deck.pdf --notes` |
| `qr.py` | **QR 코드 SVG** (공개 주소만, 비밀번호 붙은 주소 거부) | `venv/bin/python ppt/tools/qr.py https://... design/qr.svg` |
| `theme.py` | 테마 목록·CSS 만들기·새 테마·갤러리·한 장 찍기 | `venv/bin/python ppt/tools/theme.py gallery --layout 05-stats out/` |
| `frame.py` | **캡처 꾸미기**: 창(browser·mac·dark)·노트북·휴대폰 틀, 강조 상자+이름표, 번호 핀, 주변 어둡게, 개인정보 모자이크, 확대 상자, 배경(paper·dark·mesh·glow), 테마 색 | `python3 ppt/tools/frame.py in.png out.png --frame laptop --mark 365,100,830,190:"결정 카드" --dim --bg mesh --theme infographic` |
| `setup.sh` | 글꼴·아이콘 받기, 글꼴 등록 | `bash ppt/tools/setup.sh` |

- 찍을 수 없는 것: 로그인이 필요한 주소(claude.ai 아티팩트 화면 등). 아티팩트 장표는 파일을 받아 `decks/<이름>/design/project/`에 두고 찍는다.
- `deck_shots.py` 검사: **문제**(밖으로 나감, 잘림, 글이 상자 밖으로)와 **주의**(24px보다 작은 글, 한 장 320자 넘는 글, 색 10가지 넘음, 글자·바탕 대비 부족(WCAG 4.5:1, 큰 글 3:1)).
- 파이썬 패키지: `record.py`·`pdf.py`·`qr.py`는 프로젝트 venv의 playwright·qrcode를 쓴다(12-18 설치). 크롬은 `~/.cache/ms-playwright`의 것을 그대로 쓴다.
- `icon.py inline`: HTML에 `<i data-icon="truck" data-size="64" data-color="#C2410C"></i>`라고 써 두면 SVG로 바꿔 넣는다.

## 그림 재료 (`ppt/assets/`, git 제외 · setup.sh로 받음)

- **글꼴**(OFL): Noto Sans KR, Noto Serif KR, Black Han Sans, Do Hyeon, JetBrains Mono.
- **아이콘**: Lucide 약 2,500개(ISC 라이선스, 출처 표기 권장). 한 장표에 한 세트만.
- **이모지**: Noto Color Emoji가 깔려 있어 찍을 때 보인다. 보는 기기마다 모양이 달라서 친근한 방향(styles 6번)에서만 주로 쓴다.
- **사진**: 기본은 직접 그린 SVG와 실제 화면 캡처. 인터넷 사진은 출처·라이선스를 `design/CREDITS.md`에 적을 수 있을 때만.
- **그림 생성**: `superdesign` 스킬(외부 서비스, 내용이 밖으로 나가고 비용이 들 수 있음 → 쓰기 전에 확인).

## 폴더

```
ppt/
├── README.md · styles.md (디자인 방향 8개) · .gitignore
├── tools/        shot.py deck_shots.py sheet.py icon.py setup.sh
├── skills/       code-to-outline/ ppt-variants/   (.claude/skills에 링크)
├── assets/       fonts/ icons/                    (setup.sh로 받음)
└── decks/
    ├── _template/          outline.md design/ export/   ← 새 발표는 cp -r
    └── afterbell-1218/     design/project (12-18 발표 자료 사본), design/variants (총괄 Agent 시안 3개),
                            design/demo-*.json (녹화 순서), export/ (PDF, 노트 PDF, 대본, 시연 영상)
```

스킬 연결(`.claude/`는 git 제외라 원본은 여기 두고 링크, 이미 연결함):
`ln -s ../../ppt/skills/<이름> .claude/skills/<이름>`

## 설치 후보 (설치하지 않음, 필요할 때 사용자가 결정)

| 도구 | 특징 | 설치 |
|---|---|---|
| frontend-slides (zarazhangrui) | 프리셋 12개, 서로 다른 미리보기 3개 중 고르기 | `/plugin marketplace add https://github.com/zarazhangrui/frontend-slides` → `/plugin install frontend-slides@frontend-slides` |
| slide-creator (kaisersong) | 프리셋 21개, `--plan`으로 아웃라인 먼저 검토 | 저장소 안내 따름 |
| html-slides (bluedusk) | 시각 미리보기 중 고르기, 프로젝트 파일 직접 지정 | 저장소 안내 따름 |
| pptx 스킬 (Anthropic) | 실제 .pptx 생성·편집 | 이미 사용 가능 (`anthropic-skills:pptx`) |
| Office-PowerPoint-MCP-Server | python-pptx 기반 MCP (맥·리눅스) | 저장소 안내 따름 |
| ppt-mcp | 윈도우 PowerPoint를 COM으로 조작 | `claude mcp add powerpoint uvx ppt-mcp` |
