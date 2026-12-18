#!/usr/bin/env python3
"""화면 캡처 꾸미기: 창·기기 틀, 강조 상자, 번호 핀, 주변 어둡게, 개인정보 가리기, 확대 상자, 배경.

  python3 ppt/tools/frame.py in.png out.png --frame browser --url afterbell.jsangho.cloud/console
  python3 ppt/tools/frame.py in.png out.png --frame laptop --bg mesh --theme infographic
  python3 ppt/tools/frame.py in.png out.png --frame phone --crop 0,0,800,1600
  python3 ppt/tools/frame.py in.png out.png --mark 380,100,780,160:"결정 카드" --pin 360,80:1 --dim
  python3 ppt/tools/frame.py in.png out.png --blur 400,860,160,400 --zoom 380,100,780,160@br

좌표는 모두 원본 그림의 픽셀(x,y,너비,높이). 먼저 shot.py로 찍고 그림을 열어 좌표를 잡는다.
  --frame  browser | mac(밝은 창) | dark(어두운 창) | laptop | phone | none
  --mark   x,y,w,h[:이름표]    여러 번 가능. --dim이면 강조 상자 밖을 어둡게
  --pin    x,y:번호            여러 번 가능
  --blur   x,y,w,h             이름·전화번호 등 가리기(모자이크). 여러 번 가능
  --zoom   x,y,w,h[@tl|tr|bl|br]  그 부분을 2배로 확대한 상자를 모서리에
  --bg     none | paper | dark | mesh | glow | 색(#hex)   틀 바깥 배경
  --theme  테마 이름 (강조 색·배경 색을 테마에서 가져옴)
  --width  캡처가 차지할 너비(기본 1600, 휴대폰은 420)
"""
import argparse, re, sys, tempfile
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from shot import shot  # noqa: E402


def box(s: str) -> list[int]:
    return [int(float(v)) for v in s.split(",")]


def theme_vars(name: str | None) -> dict:
    v = {"accent": "#E8590C", "bg": "#F5F3EE", "ink": "#12161C", "accent2": "#2563EB"}
    if name:
        t = (HERE.parent / "themes" / f"{name}.css").read_text(encoding="utf-8")
        for k in ("accent", "bg", "ink", "accent2"):
            m = re.search(rf"--{k}:\s*(#[0-9A-Fa-f]{{3,8}})", t)
            if m: v[k] = m.group(1)
    return v


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--frame", default="browser", choices=["browser", "mac", "dark", "laptop", "phone", "none"])
    ap.add_argument("--url", default=""); ap.add_argument("--crop")
    ap.add_argument("--mark", action="append", default=[]); ap.add_argument("--pin", action="append", default=[])
    ap.add_argument("--blur", action="append", default=[]); ap.add_argument("--zoom")
    ap.add_argument("--dim", action="store_true"); ap.add_argument("--bg", default="paper")
    ap.add_argument("--theme"); ap.add_argument("--width", type=int); ap.add_argument("--pad", type=int, default=96)
    a = ap.parse_args()
    tv = theme_vars(a.theme)
    im = Image.open(a.src).convert("RGB")
    ox = oy = 0
    if a.crop:
        x, y, w, h = box(a.crop); im = im.crop((x, y, x + w, y + h)); ox, oy = x, y
    for b in a.blur:  # 모자이크: 작게 줄였다 키우기
        x, y, w, h = box(b); x -= ox; y -= oy
        reg = im.crop((x, y, x + w, y + h))
        im.paste(reg.resize((max(1, w // 14), max(1, h // 14))).resize((w, h), Image.NEAREST), (x, y))
    tmp = Path(tempfile.mkdtemp())
    src = tmp / "src.png"; im.save(src)
    W = a.width or (420 if a.frame == "phone" else 1600)
    s = W / im.width
    H = int(im.height * s)
    acc = tv["accent"]
    P = lambda v: f"{v * s:.1f}px"
    over = []
    for m in a.mark:
        geo, _, label = m.partition(":")
        x, y, w, h = box(geo); x -= ox; y -= oy
        tag = f'<span class="tag">{label.strip(chr(34))}</span>' if label else ""
        over.append(f'<div class="mk{" dim" if a.dim else ""}" style="left:{P(x)};top:{P(y)};width:{P(w)};height:{P(h)}">{tag}</div>')
    for p in a.pin:
        geo, _, n = p.partition(":")
        x, y = box(geo)[:2]; x -= ox; y -= oy
        over.append(f'<span class="pin" style="left:{x * s - 28:.1f}px;top:{y * s - 28:.1f}px">{n}</span>')
    zoom = ""
    if a.zoom:
        geo, _, at = a.zoom.partition("@")
        x, y, w, h = box(geo); x -= ox; y -= oy
        zs = min(1.8, (W * 0.85) / (w * s)) * s
        zw, zh = w * zs, h * zs
        pos = {"tl": "left:-40px;top:-40px", "tr": "right:-40px;top:-40px", "bl": "left:-40px;bottom:-40px"}.get(at or "br", "right:-40px;bottom:-40px")
        over.append(f'<div class="mk" style="left:{P(x)};top:{P(y)};width:{P(w)};height:{P(h)};border-style:dashed"></div>')
        zoom = (f'<div class="zoom" style="{pos};width:{zw:.0f}px;height:{zh:.0f}px;'
                f'background:url({src.as_uri()}) {-x * zs:.1f}px {-y * zs:.1f}px/{im.width * zs:.0f}px auto no-repeat"></div>')
    shot_html = f'<div class="scr" style="width:{W}px;height:{H}px"><img src="{src.as_uri()}" style="width:{W}px;height:{H}px">{"".join(over)}</div>'
    bar = {"browser": ("#E9EAEE", "#fff", "#666"), "mac": ("#F3F3F5", "#fff", "#777"), "dark": ("#2B2D31", "#1E1F22", "#aaa")}
    if a.frame in bar:
        c1, c2, c3 = bar[a.frame]
        inner = (f'<div class="win"><div class="bar" style="background:{c1}"><i></i><i></i><i></i>'
                 f'<span style="background:{c2};color:{c3}">{a.url}</span></div>{shot_html}</div>')
    elif a.frame == "laptop":
        inner = (f'<div class="lap"><div class="screen">{shot_html}</div></div>'
                 f'<div class="base" style="width:{W + 220}px"></div>')
    elif a.frame == "phone":
        inner = f'<div class="phone">{shot_html}<div class="notch"></div></div>'
    else:
        inner = f'<div class="plain">{shot_html}</div>'
    bgs = {"none": "transparent", "paper": tv["bg"], "dark": "#111318",
           "mesh": f"radial-gradient(900px 700px at 0% 0%, {acc}44, transparent 60%), radial-gradient(900px 700px at 100% 100%, {tv['accent2']}44, transparent 60%), {tv['bg']}",
           "glow": f"radial-gradient(1200px 800px at 50% 0%, {acc}55, transparent 70%), #0D0F14"}
    bg = bgs.get(a.bg, a.bg)
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{{margin:0}} body{{display:inline-block;background:{bg}}}
.wrap{{padding:{a.pad}px;display:flex;flex-direction:column;align-items:center;position:relative}}
.scr{{position:relative;overflow:hidden}} .scr img{{display:block}}
.win{{border-radius:14px;overflow:hidden;box-shadow:0 40px 100px rgba(0,0,0,.28),0 0 0 1px rgba(0,0,0,.08);position:relative}}
.bar{{height:52px;display:flex;align-items:center;gap:10px;padding:0 20px}}
.bar i{{width:15px;height:15px;border-radius:50%;background:#FF5F57}} .bar i:nth-child(2){{background:#FEBC2E}} .bar i:nth-child(3){{background:#28C840}}
.bar span{{flex:1;margin:0 120px 0 24px;height:32px;border-radius:8px;font:18px/32px 'JetBrains Mono',monospace;padding:0 16px;white-space:nowrap;overflow:hidden}}
.lap{{background:#1B1C1F;padding:26px 26px 34px;border-radius:26px 26px 0 0;box-shadow:0 30px 80px rgba(0,0,0,.3)}}
.base{{height:30px;background:linear-gradient(#D9DADD,#A9ABB0);border-radius:0 0 26px 26px;position:relative}}
.base::after{{content:"";position:absolute;left:50%;top:0;width:200px;height:12px;margin-left:-100px;background:#BFC1C5;border-radius:0 0 12px 12px}}
.phone{{background:#0E0E10;padding:20px;border-radius:64px;box-shadow:0 40px 100px rgba(0,0,0,.35),inset 0 0 0 3px #3A3A3E;position:relative}}
.phone .scr{{border-radius:46px}} .notch{{position:absolute;left:50%;top:34px;width:120px;height:34px;margin-left:-60px;background:#0E0E10;border-radius:20px}}
.plain{{border-radius:12px;overflow:hidden;box-shadow:0 30px 80px rgba(0,0,0,.25)}}
.mk{{position:absolute;border:5px solid {acc};border-radius:12px}}
.mk.dim{{box-shadow:0 0 0 4000px rgba(10,12,16,.5)}}
.mk .tag{{position:absolute;left:-5px;top:-50px;background:{acc};color:#fff;font:700 24px/1 'Noto Sans KR';padding:10px 16px;border-radius:8px;white-space:nowrap}}
.pin{{position:absolute;width:56px;height:56px;border-radius:50%;background:{acc};color:#fff;font:800 28px/56px 'JetBrains Mono';text-align:center;box-shadow:0 6px 18px rgba(0,0,0,.3);border:3px solid #fff;box-sizing:border-box;line-height:50px}}
.zoom{{position:absolute;border:6px solid #fff;border-radius:16px;box-shadow:0 0 0 3px {acc},0 30px 70px rgba(0,0,0,.35);z-index:3}}
.anchor{{position:relative;display:flex;flex-direction:column;align-items:center}}
</style></head><body><div class="wrap"><div class="anchor">{inner}{zoom}</div></div></body></html>"""
    page = tmp / "frame.html"; page.write_text(html, encoding="utf-8")
    fw = W + 2 * a.pad + (220 if a.frame == "laptop" else 40 if a.frame == "phone" else 0)
    fh = H + 2 * a.pad + {"browser": 52, "mac": 52, "dark": 52, "laptop": 90, "phone": 40}.get(a.frame, 0)
    print(shot(str(page), a.out, size=f"{fw}x{fh}"))


if __name__ == "__main__":
    main()
