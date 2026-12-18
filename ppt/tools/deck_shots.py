#!/usr/bin/env python3
"""슬라이드 묶음을 한 장씩 PNG로 찍고, 넘치는 글을 찾고, 한 장짜리 모아 보기를 만든다.

  python3 ppt/tools/deck_shots.py <project 폴더> <출력 폴더>
    project 폴더: deck.json(order) + deck.css + slides/<id>.html  (Claude 슬라이드 아티팩트 구조)
    또는 HTML 파일들이 든 폴더(각 파일이 1920x1080 한 장): --plain

출력: <id>.png, sheet.png(모아 보기), report.txt(넘침 목록)
넘침 판정: 슬라이드(1920x1080) 밖으로 나간 요소, 그리고 내용이 상자보다 커서 잘리는 요소.
"""
import argparse, json, re, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from shot import run, shot  # noqa: E402
from sheet import sheet  # noqa: E402

W, H = 1920, 1080
CHECK = """<script>
addEventListener('load', () => setTimeout(() => {
  const s = document.querySelector('section') || document.body, R = s.getBoundingClientRect(), bad = [];
  const name = e => e.tagName.toLowerCase() + (e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : '')
    + ' "' + (e.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 30) + '"';
  const skip = e => e.closest('.shot-crop, [data-clip], .browser .bar');  // 일부러 자른 캡처·창 주소줄은 검사하지 않음
  for (const e of s.querySelectorAll('*')) {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height || skip(e)) continue;
    if (r.right > R.right + 2 || r.bottom > R.bottom + 2) bad.push('밖으로: ' + name(e) + ` (${Math.round(r.right - R.right)}px, ${Math.round(r.bottom - R.bottom)}px)`);
    const st = getComputedStyle(e);
    if (e.scrollHeight > e.clientHeight + 2 && st.overflowY !== 'visible' && e.clientHeight) bad.push('잘림: ' + name(e));
    const ownText = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());  // 장식선(글 없는 상자)은 빼기
    if (e.scrollWidth > e.clientWidth + 2 && e.clientWidth) {
      if (st.overflowX !== 'visible') bad.push('잘림(가로): ' + name(e));
      else if (ownText) bad.push('글이 상자 밖으로(가로): ' + name(e));
    }
  }
  // 주의(틀린 건 아니지만 고칠 만한 것): 작은 글자, 글 많은 장, 색이 많은 장
  const small = new Set(), colors = new Set();
  for (const e of s.querySelectorAll('*')) {
    const st = getComputedStyle(e), r = e.getBoundingClientRect();
    if (!r.width || st.visibility === 'hidden' || st.display === 'none') continue;
    const own = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && !skip(e);
    if (own && parseFloat(st.fontSize) < 24) small.add(Math.round(parseFloat(st.fontSize)) + 'px ' + name(e).slice(0, 40));
    if (own) colors.add(st.color);
    if (st.backgroundColor !== 'rgba(0, 0, 0, 0)') colors.add(st.backgroundColor);
  }
  // 대비(WCAG): 글 색 vs 실제 바탕 색. 바탕에 그림·그라데이션이 있으면 건너뜀
  const rgb = c => { const v = (c.match(/[\\d.]+/g) || []).map(Number); return c.startsWith('color(') ? v.map((x, i) => i < 3 ? x * 255 : x) : v; };
  const lum = ([r, g, b]) => { const f = v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); };
  const low = [];
  for (const e of s.querySelectorAll('*')) {
    if (skip(e) || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const st = getComputedStyle(e); if (st.display === 'none' || st.visibility === 'hidden' || +st.opacity === 0) continue;
    const r = e.getBoundingClientRect(); let bg = null;
    const stack = document.elementsFromPoint(r.left + Math.min(12, r.width / 2), r.top + r.height / 2);  // 글 아래에 실제로 깔린 것들
    for (const a of stack.slice(Math.max(0, stack.indexOf(e)))) { const cs = getComputedStyle(a);
      if (cs.backgroundImage !== 'none' && a !== s) { bg = 'skip'; break; }
      const c = rgb(cs.backgroundColor); if (c.length >= 3 && (c[3] === undefined || c[3] > .5)) { bg = c; break; } }
    if (!bg || bg === 'skip') continue;
    let fg = rgb(st.color); if (fg[3] !== undefined && fg[3] < 1) fg = fg.slice(0, 3).map((x, i) => x * fg[3] + bg[i] * (1 - fg[3]));  // 반투명 글자는 바탕과 섞어서
    const L1 = lum(fg), L2 = lum(bg); const ratio = (Math.max(L1, L2) + .05) / (Math.min(L1, L2) + .05);
    const big = parseFloat(st.fontSize) >= 32 || (parseFloat(st.fontSize) >= 24 && +st.fontWeight >= 700);
    if (ratio < (big ? 3 : 4.5)) low.push(ratio.toFixed(1) + ':1 ' + name(e).slice(0, 36));
  }
  if (low.length) bad.push(`주의: 글자와 바탕 대비 부족 ${low.length}곳 (예: ${low.slice(0, 2).join(' / ')})`);
  const chars = (s.innerText || '').replace(/\\s/g, '').length;
  if (small.size) bad.push(`주의: 24px보다 작은 글 ${small.size}곳 (예: ${[...small].slice(0, 2).join(' / ')})`);
  if (chars > 320) bad.push(`주의: 글이 많음 ${chars}자 (한 장 320자 이하 권장)`);
  if (colors.size > 10) bad.push(`주의: 색이 많음 ${colors.size}가지 (글·바탕·포인트 + 회색 단계 권장)`);
  const pre = document.createElement('pre'); pre.id = 'OVF'; pre.textContent = JSON.stringify([...new Set(bad)].slice(0, 12));
  pre.style.display = 'none'; document.body.appendChild(pre);
}, 200));
</script>"""
FRAME = """<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<style>{css}
html,body{{margin:0;padding:0;width:{W}px;height:{H}px;overflow:hidden}}
section{{width:{W}px;height:{H}px;overflow:hidden;position:relative}}
.rise{{animation:none!important;opacity:1!important;transform:none!important}}
aside{{display:none!important}}
</style></head><body>{body}{check}</body></html>"""


def slides(project: Path, plain: bool) -> list[tuple[str, Path]]:
    if plain:
        return [(p.stem, p) for p in sorted(project.glob("*.html"))]
    order = json.loads((project / "deck.json").read_text(encoding="utf-8"))["order"]
    return [(i, project / "slides" / f"{i}.html") for i in order]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("out")
    ap.add_argument("--plain", action="store_true", help="폴더 안 HTML 파일을 그대로 한 장씩")
    ap.add_argument("--cols", type=int, default=4)
    a = ap.parse_args()
    project, out = Path(a.project).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    css = "" if a.plain else (project / "deck.css").read_text(encoding="utf-8")
    report, pngs = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for n, (sid, path) in enumerate(slides(project, a.plain), 1):
            body = path.read_text(encoding="utf-8")
            if a.plain:
                html = body.replace("</body>", CHECK + "</body>") if "</body>" in body else body + CHECK
            else:
                html = FRAME.format(css=css, body=body, check=CHECK, W=W, H=H)
            page = Path(tmp) / f"{sid}.html"
            page.write_text(html, encoding="utf-8")
            png = shot(str(page), str(out / f"{n:02d}_{sid}.png"))
            pngs.append((f"{n}. {sid}", png))
            dom = run([f"--window-size={W},{H}", "--dump-dom", page.as_uri()], 2500).stdout
            m = re.search(r'<pre id="OVF"[^>]*>(.*?)</pre>', dom, re.S)
            bad = json.loads(m.group(1).replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")) if m else ["(검사 실패)"]
            err = [b for b in bad if not b.startswith("주의")]
            report.append(f"{n:02d} {sid}: " + ("문제 없음" if not err else f"문제 {len(err)}건") + (f", 주의 {len(bad) - len(err)}건" if len(bad) > len(err) else ""))
            report += [f"    - {b}" for b in bad]
            print("\n".join(report[-1 - len(bad):]))
    (out / "report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(sheet(pngs, str(out / "sheet.png"), cols=a.cols))


if __name__ == "__main__":
    main()
