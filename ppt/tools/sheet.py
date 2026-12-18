#!/usr/bin/env python3
"""여러 PNG를 이름표를 붙여 한 장으로 모은다 (시안 비교, 장표 전체 훑어보기).

  python3 ppt/tools/sheet.py out.png a.png b.png c.png --cols 3
  python3 ppt/tools/sheet.py out.png design/variants/cover-*.png
"""
import argparse, glob, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).resolve().parent.parent / "assets/fonts/NotoSansKR[wght].ttf"


def sheet(items: list[tuple[str, str]], out: str, cols: int = 3, thumb_w: int = 640) -> str:
    """items: (이름표, 그림 경로)"""
    ims = [(label, Image.open(p).convert("RGB")) for label, p in items]
    th = max(int(im.height * thumb_w / im.width) for _, im in ims)
    pad, lab = 24, 44
    rows = (len(ims) + cols - 1) // cols
    W = cols * thumb_w + (cols + 1) * pad
    H = rows * (th + lab) + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), (236, 233, 226))
    d = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(str(FONT), 24)
    except OSError:
        font = ImageFont.load_default()
    for i, (label, im) in enumerate(ims):
        r, c = divmod(i, cols)
        x, y = pad + c * (thumb_w + pad), pad + r * (th + lab + pad)
        t = im.resize((thumb_w, int(im.height * thumb_w / im.width)))
        canvas.paste(t, (x, y + lab))
        d.rectangle([x, y + lab, x + thumb_w - 1, y + lab + t.height - 1], outline=(180, 174, 162))
        d.text((x, y + 6), label, fill=(30, 34, 40), font=font)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out"); ap.add_argument("images", nargs="+")
    ap.add_argument("--cols", type=int, default=3)
    a = ap.parse_args()
    files = [f for g in a.images for f in sorted(glob.glob(g))]
    print(sheet([(Path(f).stem, f) for f in files], a.out, a.cols))
