#!/usr/bin/env python3
"""화면 캡처: 주소나 HTML 파일을 PNG로 찍는다 (설치된 headless 크롬 사용, 추가 설치 없음).

  python3 ppt/tools/shot.py http://127.0.0.1:8090/console out.png
  python3 ppt/tools/shot.py design/cover-a.html out.png --size 1920x1080
  python3 ppt/tools/shot.py page.html out.png --full      # 세로로 긴 페이지 전체 (높이를 재서 찍음)

로그인이 필요한 주소(claude.ai 아티팩트 등)는 찍을 수 없다. 로컬 HTML이나 터널 주소를 쓴다.
"""
import argparse, glob, os, re, subprocess, sys, tempfile
from pathlib import Path


def chrome() -> str:
    env = os.environ.get("PPT_CHROME")
    if env:
        return env
    pats = ["~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell",
            "~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome"]
    for p in pats:
        hits = sorted(glob.glob(os.path.expanduser(p)))
        if hits:
            return hits[-1]
    for name in ("chromium", "chromium-browser", "google-chrome"):
        for d in os.environ.get("PATH", "").split(":"):
            if os.path.exists(os.path.join(d, name)):
                return os.path.join(d, name)
    sys.exit("크롬을 찾지 못함: PPT_CHROME=/경로/chrome 로 지정")


def url_of(target: str) -> str:
    if re.match(r"^[a-z]+://", target):
        return target
    p = Path(target).resolve()
    if not p.exists():
        sys.exit(f"파일 없음: {target}")
    return p.as_uri()


def run(args: list[str], wait_ms: int) -> subprocess.CompletedProcess:
    base = [chrome(), "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
            "--force-device-scale-factor=1", f"--virtual-time-budget={wait_ms}",
            "--allow-file-access-from-files"]
    return subprocess.run(base + args, capture_output=True, text=True, timeout=120)


def page_height(url: str, width: int, wait_ms: int) -> int:
    """--full: iframe에 띄워 문서 높이를 재고, dump-dom으로 읽는다 (같은 출처인 로컬 파일만 정확)."""
    js = ("<script>addEventListener('load',()=>setTimeout(()=>{try{document.title='H='+"
          "document.getElementById('f').contentDocument.documentElement.scrollHeight}catch(e){}},300))</script>")
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(f'<iframe id=f src="{url}" style="width:{width}px;height:1000px;border:0"></iframe>' + js)
    r = run([f"--window-size={width},1000", "--dump-dom", Path(f.name).as_uri()], wait_ms)
    os.unlink(f.name)
    m = re.search(r"H=(\d+)", r.stdout)
    return max(int(m.group(1)) if m else 1000, 1000)


def shot(target: str, out: str, size: str = "1920x1080", wait_ms: int = 2500, full: bool = False) -> str:
    w, h = (int(x) for x in size.lower().split("x"))
    url = url_of(target)
    if full:
        h = max(h, page_height(url, w, wait_ms))
    out = str(Path(out).resolve())
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    r = run([f"--window-size={w},{h}", f"--screenshot={out}", url], wait_ms)
    if not Path(out).exists():
        sys.exit(f"캡처 실패: {r.stderr[-500:]}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", help="주소(http...) 또는 HTML 파일")
    ap.add_argument("out", help="저장할 PNG")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--wait", type=int, default=2500, help="그리기를 기다릴 시간(ms, 애니메이션 포함)")
    ap.add_argument("--full", action="store_true", help="세로 전체")
    a = ap.parse_args()
    print(shot(a.target, a.out, a.size, a.wait, a.full))
