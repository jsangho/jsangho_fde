#!/usr/bin/env python3
"""테마·레이아웃: 테마 CSS 만들기, 레이아웃 틀을 테마별로 찍어 비교하기.

  python3 ppt/tools/theme.py list                                   # 테마·레이아웃 목록
  python3 ppt/tools/theme.py build blueprint deck.css               # base + 테마 = 장표용 CSS 한 파일 (아티팩트 deck.css로 그대로)
  python3 ppt/tools/theme.py gallery --theme warm out/              # 한 테마로 레이아웃 13개 전부
  python3 ppt/tools/theme.py gallery --layout 05-stats out/         # 한 레이아웃을 테마 8개로
  python3 ppt/tools/theme.py gallery --theme poster --layout 01-cover,04-big-number out/
  python3 ppt/tools/theme.py page 09-hub control out.png            # 한 장
  python3 ppt/tools/theme.py render my-slide.html swiss out.png     # 내가 만든 <section> 파일을 테마로 찍기
  python3 ppt/tools/theme.py new brand --from "#0E7C66" --font serif [--dark] [--shape round|square|line]
                                                                    # 브랜드 색 하나로 새 테마 만들기 (themes/brand.css)

레이아웃 안의 {{ASSETS}}는 ppt/assets 경로로, {{QR}}는 QR 그림(venv의 qrcode 있으면 실제, 없으면 자리)으로,
<i data-icon="..."></i>는 아이콘 SVG로 바뀐다.
"""
import argparse, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
THEMES, LAYOUTS, ASSETS = ROOT / "themes", ROOT / "layouts", ROOT / "assets"
sys.path.insert(0, str(HERE))
from shot import shot  # noqa: E402
from sheet import sheet  # noqa: E402
import icon  # noqa: E402

ICON = re.compile(r'<i data-icon="([\w-]+)"((?:\s+data-[\w-]+="[^"]*")*)\s*></i>')


def themes() -> list[str]:
    return sorted(p.stem for p in THEMES.glob("*.css") if p.stem != "base")


def layouts() -> list[str]:
    return sorted(p.stem for p in LAYOUTS.glob("*.html"))


def _hex(c): c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
def _mix(a, b, t): return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(_hex(a), _hex(b)))
def _lum(c):
    f = lambda v: (v / 255) / 12.92 if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4
    r, g, b = _hex(c); return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)


def new_theme(name: str, base: str, font: str, dark: bool, shape: str) -> str:
    """브랜드 색 하나에서 바탕·글·옅은 색·보조 색을 계산한다 (보조 색은 색상환 반대편 근처)."""
    import colorsys
    r, g, b = (v / 255 for v in _hex(base))
    h, l, s_ = colorsys.rgb_to_hls(r, g, b)
    comp = "#" + "".join(f"{round(v * 255):02X}" for v in colorsys.hls_to_rgb((h + .45) % 1, min(.55, max(.45, l)), min(.85, s_ + .1)))
    third = "#" + "".join(f"{round(v * 255):02X}" for v in colorsys.hls_to_rgb((h + .2) % 1, .42, min(.7, s_)))
    if dark:
        bg, bg2, ink, sub, muted = _mix(base, "#0A0A0C", .9), _mix(base, "#0A0A0C", .84), "#F3F4F6", "#B4B9C2", "#7D838D"
        accent = _mix(base, "#FFFFFF", .25) if _lum(base) < .2 else base
        card, line, tint = _mix(base, "#0A0A0C", .8), _mix(base, "#0A0A0C", .7), _mix(base, "#0A0A0C", .72)
    else:
        bg, bg2, ink, sub, muted = "#FFFFFF", _mix(base, "#FFFFFF", .94), _mix(base, "#111111", .85), "#4B5563", "#9CA3AF"
        accent = base if _lum(base) < .35 else _mix(base, "#000000", .35)
        card, line, tint = _mix(base, "#FFFFFF", .97), _mix(base, "#FFFFFF", .86), _mix(base, "#FFFFFF", .9)
    on = "#FFFFFF" if _lum(accent) < .4 else "#111111"
    fonts = {"sans": ("'Noto Sans KR',sans-serif", 900), "serif": ("'Noto Serif KR',serif", 900),
             "poster": ("'Black Han Sans',sans-serif", 400), "round": ("'Do Hyeon',sans-serif", 400), "mono": ("'Noto Sans KR',sans-serif", 800)}
    fh, fw = fonts.get(font, fonts["sans"])
    radius = {"round": "28px", "square": "0px", "line": "0px"}.get(shape, "16px")
    extra = "\nsection .card, section .card.tint { background: transparent; border: 0; border-top: 3px solid var(--ink); border-radius: 0; padding: 28px 0 0; }" if shape == "line" else ""
    return (f"/* {name}: 브랜드 색 {base}에서 만든 테마 (theme.py new) */\n"
            f":root {{ --bg:{bg}; --bg2:{bg2}; --ink:{ink}; --sub:{sub}; --muted:{muted}; --accent:{accent}; --accent2:{comp}; --accent3:{third}; --on-accent:{on};\n"
            f"  --line:{line}; --card:{card}; --card-line:{line}; --tint:{tint}; --dark:{_mix(base, '#000000', .8)}; --on-dark:#FFFFFF;\n"
            f"  --f-head:{fh}; --head-weight:{fw}; --title-size:64px; --title-track:-1px; --radius:{radius}; --border-w:{'0px' if shape == 'line' else '1px'}; --shadow:none; }}{extra}\n")


def css(theme: str) -> str:
    t = THEMES / f"{theme}.css"
    if not t.exists():
        sys.exit(f"없는 테마: {theme} (있는 것: {', '.join(themes())})")
    return (THEMES / "base.css").read_text(encoding="utf-8") + "\n/* ---- 테마: " + theme + " ---- */\n" + t.read_text(encoding="utf-8")


def fill(body: str, url: str = "https://afterbell.jsangho.cloud/console") -> str:
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S).replace("{{ASSETS}}", ASSETS.as_uri())
    if "{{QR}}" in body:
        try:
            import qr
            q = qr.qr_svg(url, 360, "#111111", "#ffffff")
        except Exception:
            q = '<div style="width:360px;height:360px;border:3px dashed var(--line);display:flex;align-items:center;justify-content:center" class="small">QR (qr.py)</div>'
        body = body.replace("{{QR}}", f'<div style="padding:20px;background:#fff;border-radius:16px">{q}</div>')

    def rep(m):
        at = dict(re.findall(r'data-([\w-]+)="([^"]*)"', m.group(2)))
        return icon.svg(m.group(1), int(at.get("size", 48)), at.get("color", "currentColor"), float(at.get("stroke", 2)))
    return ICON.sub(rep, body)


def page_html(body: str, theme: str) -> str:
    return (f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>{css(theme)}\n'
            "html,body{margin:0;width:1920px;height:1080px;overflow:hidden}</style></head><body>" + fill(body) + "</body></html>")


def render(body: str, theme: str, out: str) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(page_html(body, theme))
    return shot(f.name, out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    b = sub.add_parser("build"); b.add_argument("theme"); b.add_argument("out")
    g = sub.add_parser("gallery"); g.add_argument("out"); g.add_argument("--theme"); g.add_argument("--layout"); g.add_argument("--cols", type=int)
    p = sub.add_parser("page"); p.add_argument("layout"); p.add_argument("theme"); p.add_argument("out")
    r = sub.add_parser("render"); r.add_argument("html"); r.add_argument("theme"); r.add_argument("out")
    n = sub.add_parser("new"); n.add_argument("name"); n.add_argument("--from", dest="base", required=True)
    n.add_argument("--font", default="sans", choices=["sans", "serif", "poster", "round", "mono"]); n.add_argument("--dark", action="store_true")
    n.add_argument("--shape", default="soft", choices=["soft", "round", "square", "line"])
    a = ap.parse_args()
    if a.cmd == "list":
        print("테마:", ", ".join(themes())); print("레이아웃:", ", ".join(layouts()))
    elif a.cmd == "new":
        out = THEMES / f"{a.name}.css"
        if out.exists():
            sys.exit(f"이미 있음: {out} (다른 이름으로)")
        out.write_text(new_theme(a.name, a.base, a.font, a.dark, a.shape), encoding="utf-8"); print(out)
    elif a.cmd == "build":
        Path(a.out).write_text(css(a.theme), encoding="utf-8"); print(a.out)
    elif a.cmd == "page":
        print(render((LAYOUTS / f"{a.layout}.html").read_text(encoding="utf-8"), a.theme, a.out))
    elif a.cmd == "render":
        print(render(Path(a.html).read_text(encoding="utf-8"), a.theme, a.out))
    else:
        ts = [a.theme] if a.theme and "," not in a.theme else (a.theme.split(",") if a.theme else themes())
        ls = a.layout.split(",") if a.layout else layouts()
        out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
        items = []
        for t in ts:
            for l in ls:
                png = out / f"{l}__{t}.png"
                render((LAYOUTS / f"{l}.html").read_text(encoding="utf-8"), t, str(png))
                items.append((f"{l} · {t}" if len(ts) > 1 and len(ls) > 1 else t if len(ts) > 1 else l, str(png)))
                print(png.name)
        cols = a.cols or (4 if len(items) > 6 else 3 if len(items) > 4 else len(items))
        print(sheet(items, str(out / "sheet.png"), cols=cols))


if __name__ == "__main__":
    main()
