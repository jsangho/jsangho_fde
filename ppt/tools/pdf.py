#!/usr/bin/env python3
"""장표 전체를 PDF 한 파일로 (한 장 = 한 쪽, 1920x1080). 출력·제출용.

  venv/bin/python ppt/tools/pdf.py <project 폴더> out.pdf          # deck.json + deck.css + slides/
  venv/bin/python ppt/tools/pdf.py <폴더> out.pdf --plain          # HTML 파일들(각 파일 한 장)
  venv/bin/python ppt/tools/pdf.py <project 폴더> out.pdf --notes  # 쪽마다 아래에 발표 노트(대본용, A4 가로 아님)

발표 노트(<aside>)는 기본으로 숨긴다. 애니메이션은 끝난 모습으로 찍는다.
"""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from shot import chrome  # noqa: E402

W, H = 1920, 1080


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("out")
    ap.add_argument("--plain", action="store_true"); ap.add_argument("--notes", action="store_true")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    if a.plain:
        bodies = [re.sub(r"(?s).*<body[^>]*>|</body>.*", "", p.read_text(encoding="utf-8")) for p in sorted(project.glob("*.html"))]
        styles = "".join(m for p in sorted(project.glob("*.html")) for m in re.findall(r"(?s)<style[^>]*>.*?</style>", p.read_text(encoding="utf-8")))
        css = ""
    else:
        order = json.loads((project / "deck.json").read_text(encoding="utf-8"))["order"]
        bodies = [(project / "slides" / f"{i}.html").read_text(encoding="utf-8") for i in order]
        css, styles = (project / "deck.css").read_text(encoding="utf-8"), ""
    page_h = H + (360 if a.notes else 0)
    notes_css = ("aside{display:none!important} .note{position:absolute;left:0;top:1080px;width:1920px;height:360px;box-sizing:border-box;"
                 "padding:32px 128px;font:26px/1.6 'Noto Sans KR';color:#222;background:#fff;border-top:2px solid #ccc}")
    if a.notes:  # 노트는 슬라이드 상자 밖(아래)에 따로 둔다
        bodies = [b + '<div class="note">' + "".join(re.findall(r"(?s)<aside[^>]*>(.*?)</aside>", b)) + "</div>" for b in bodies]
    doc = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">{styles}<style>{css}
@page{{size:{W}px {page_h}px;margin:0}} html,body{{margin:0;padding:0}}
.pg-wrap{{width:{W}px;height:{page_h}px;position:relative;overflow:hidden;page-break-after:always}}
section{{width:{W}px!important;height:{H}px!important;overflow:hidden;position:relative}}
.rise{{animation:none!important;opacity:1!important;transform:none!important}} {notes_css}
</style></head><body>{''.join(f'<div class="pg-wrap">{b}</div>' for b in bodies)}</body></html>"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome())
        pg = b.new_page(viewport={"width": W, "height": page_h})
        pg.set_content(doc, wait_until="load")
        pg.wait_for_timeout(800)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        pg.pdf(path=a.out, width=f"{W}px", height=f"{page_h}px", print_background=True, prefer_css_page_size=True)
        b.close()
    print(f"{a.out} ({len(bodies)}쪽)")


if __name__ == "__main__":
    main()
