#!/usr/bin/env python3
"""시연 백업 영상: 화면 조작 순서(steps.json)대로 브라우저를 움직이며 녹화한다 → .webm + .gif
발표 날 서버나 로그인이 말썽이면 이 영상으로 대신한다. (프로젝트 venv의 playwright 사용)

  venv/bin/python ppt/tools/record.py steps.json out/demo        # out/demo.webm, out/demo.gif
  venv/bin/python ppt/tools/record.py steps.json out/demo --size 1600x900 --gif-fps 6 --gif-width 960

steps.json 예 (위에서부터 차례로):
  [{"goto": "https://afterbell.jsangho.cloud/console"},
   {"wait": 2},
   {"click": "text=174"},                       # 글자나 CSS 선택자
   {"wait_for": "text=총괄 Agent 보고", "timeout": 30},
   {"scroll": "#leadcard"},
   {"type": ["#leadq", "174 보상 알려줘"]},
   {"press": "Enter"},
   {"shot": "after-click.png"},                 # 중간 캡처
   {"wait": 3}]

로그인(Basic Auth)이 필요하면 환경변수 PPT_AUTH="사용자:비밀번호" 또는 --auth-file 파일(한 줄 "사용자:비밀번호").
비밀번호는 화면·기록에 쓰지 않는다. 지급·발송 같은 되돌릴 수 없는 버튼은 steps에 넣지 않는다.
"""
import argparse, glob, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from shot import chrome  # noqa: E402


def ffmpeg() -> str | None:
    for p in [shutil.which("ffmpeg")] + sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/ffmpeg-*/ffmpeg-linux"))):
        if p:
            return p
    return None


def to_gif(webm: Path, gif: Path, fps: int, width: int) -> bool:
    ff = ffmpeg()
    if not ff:
        return False
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([ff, "-loglevel", "error", "-i", str(webm), "-r", str(fps), f"{d}/%05d.png"], capture_output=True, text=True)
        frames = sorted(Path(d).glob("*.png"))
        if r.returncode or not frames:
            print("gif 변환 실패:", r.stderr[-300:]); return False
        ims = []
        for f in frames:
            im = Image.open(f).convert("RGB")
            ims.append(im.resize((width, int(im.height * width / im.width))).quantize(colors=128))
        ims[0].save(gif, save_all=True, append_images=ims[1:], duration=int(1000 / fps), loop=0, optimize=True)
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("steps"); ap.add_argument("out", help="확장자 없이: out/demo → demo.webm, demo.gif")
    ap.add_argument("--size", default="1600x900"); ap.add_argument("--gif-fps", type=int, default=5)
    ap.add_argument("--gif-width", type=int, default=960); ap.add_argument("--no-gif", action="store_true")
    ap.add_argument("--auth-file")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    w, h = (int(x) for x in a.size.split("x"))
    steps = json.loads(Path(a.steps).read_text(encoding="utf-8"))
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    auth = os.environ.get("PPT_AUTH") or (Path(a.auth_file).read_text().strip() if a.auth_file else None)
    creds = dict(zip(("username", "password"), auth.split(":", 1))) if auth else None
    with tempfile.TemporaryDirectory() as vd, sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome())
        ctx = b.new_context(viewport={"width": w, "height": h}, record_video_dir=vd, record_video_size={"width": w, "height": h},
                            http_credentials=creds, locale="ko-KR")
        pg = ctx.new_page()
        for i, s in enumerate(steps, 1):
            k, v = next(iter(s.items()))
            to = s.get("timeout", 15) * 1000
            print(f"{i:02d} {k} {v if k != 'type' else v[0]}")
            if k == "goto": pg.goto(v, timeout=to)
            elif k == "wait": pg.wait_for_timeout(v * 1000)
            elif k == "click": pg.locator(v).first.click(timeout=to)
            elif k == "wait_for": pg.locator(v).first.wait_for(timeout=to)
            elif k == "scroll": pg.locator(v).first.scroll_into_view_if_needed(timeout=to)
            elif k == "type": pg.locator(v[0]).first.fill(v[1], timeout=to)
            elif k == "press": pg.keyboard.press(v)
            elif k == "shot": pg.screenshot(path=str(out.parent / v))
            else: sys.exit(f"모르는 단계: {k}")
        pg.wait_for_timeout(500)
        video = Path(pg.video.path())
        ctx.close(); b.close()
        webm = out.with_suffix(".webm"); shutil.move(str(video), webm)
    print(webm)
    if not a.no_gif:
        gif = out.with_suffix(".gif")
        print(gif if to_gif(webm, gif, a.gif_fps, a.gif_width) else "gif 없음 (webm만)")


if __name__ == "__main__":
    main()
