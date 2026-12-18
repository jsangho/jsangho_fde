#!/usr/bin/env python3
"""아이콘 찾기·꺼내기 (Lucide, ISC 라이선스, ppt/assets/icons).

  python3 ppt/tools/icon.py find 배달            # 이름·태그로 찾기 (한국어는 아래 사전으로 영어 변환)
  python3 ppt/tools/icon.py find truck
  python3 ppt/tools/icon.py svg truck --size 64 --color "#C2410C" --stroke 2   # 장표에 바로 붙일 SVG 한 줄
  python3 ppt/tools/icon.py sheet out.png truck bell server bot                # 여러 아이콘 미리보기
  python3 ppt/tools/icon.py inline slide.html   # <i data-icon="truck" data-size="64" data-color="#C2410C"></i>를 SVG로 바꿔 넣음
"""
import argparse, json, re, sys
from pathlib import Path

ICONS = Path(__file__).resolve().parent.parent / "assets/icons"
KO = {  # 자주 쓰는 한국어 → 영어 검색어
    "배달": "truck", "주문": "shopping", "결제": "credit-card", "돈": "banknote", "보상": "gift", "쿠폰": "ticket",
    "서버": "server", "장애": "alert", "경보": "siren", "알림": "bell", "시간": "clock", "사람": "user", "고객": "users",
    "가게": "store", "라이더": "bike", "로봇": "bot", "에이전트": "bot", "코드": "code", "배포": "rocket", "데이터": "database",
    "그래프": "chart", "검색": "search", "확인": "check", "금지": "ban", "메일": "mail", "전화": "phone", "문서": "file",
    "설정": "settings", "보안": "shield", "자물쇠": "lock", "연결": "link", "네트워크": "network", "구름": "cloud",
}


def tags() -> dict:
    return json.loads((ICONS / "tags.json").read_text(encoding="utf-8"))


def find(q: str) -> list[str]:
    q = KO.get(q, q).lower()
    hits = []
    for name, ts in tags().items():
        score = 3 if name == q else 2 if q in name else 1 if any(q in t for t in ts) else 0
        if score:
            hits.append((-score, name))
    return [n for _, n in sorted(hits)]


def svg(name: str, size: int = 48, color: str = "currentColor", stroke: float = 2) -> str:
    p = ICONS / f"{name}.svg"
    if not p.exists():
        sys.exit(f"없는 아이콘: {name} (find로 찾기)")
    s = re.sub(r"<!--.*?-->", "", p.read_text(encoding="utf-8"), flags=re.S)
    s = re.sub(r'\swidth="\d+"', f' width="{size}"', s, count=1)
    s = re.sub(r'\sheight="\d+"', f' height="{size}"', s, count=1)
    s = s.replace('stroke="currentColor"', f'stroke="{color}"')
    s = re.sub(r'stroke-width="[\d.]+"', f'stroke-width="{stroke}"', s, count=1)
    s = re.sub(r'\sclass="[^"]*"', "", s)
    return " ".join(s.split())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find"); f.add_argument("q"); f.add_argument("-n", type=int, default=20)
    s = sub.add_parser("svg"); s.add_argument("name"); s.add_argument("--size", type=int, default=48)
    s.add_argument("--color", default="currentColor"); s.add_argument("--stroke", type=float, default=2)
    sh = sub.add_parser("sheet"); sh.add_argument("out"); sh.add_argument("names", nargs="+")
    il = sub.add_parser("inline"); il.add_argument("files", nargs="+")
    a = ap.parse_args()
    if a.cmd == "find":
        print("\n".join(find(a.q)[: a.n]) or "없음")
    elif a.cmd == "svg":
        print(svg(a.name, a.size, a.color, a.stroke))
    elif a.cmd == "inline":
        pat = re.compile(r'<i data-icon="([\w-]+)"((?:\s+data-[\w-]+="[^"]*")*)\s*></i>')
        def rep(m):
            at = dict(re.findall(r'data-([\w-]+)="([^"]*)"', m.group(2)))
            return svg(m.group(1), int(at.get("size", 48)), at.get("color", "currentColor"), float(at.get("stroke", 2)))
        for f in a.files:
            t = Path(f).read_text(encoding="utf-8"); n = len(pat.findall(t))
            Path(f).write_text(pat.sub(rep, t), encoding="utf-8"); print(f"{f}: 아이콘 {n}개")
    else:
        import tempfile
        sys.path.insert(0, str(Path(__file__).parent))
        from shot import shot
        cells = "".join(f'<div style="display:flex;flex-direction:column;align-items:center;gap:8px;width:160px">{svg(n, 72, "#12161C")}'
                        f'<span style="font:16px monospace">{n}</span></div>' for n in a.names)
        html = f'<body style="margin:0;padding:32px;background:#F5F3EE;display:flex;flex-wrap:wrap;gap:24px">{cells}</body>'
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as t:
            t.write(html)
        rows = (len(a.names) + 5) // 6
        print(shot(t.name, a.out, size=f"{6 * 184 + 64}x{rows * 150 + 64}"))
