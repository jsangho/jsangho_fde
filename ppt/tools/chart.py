#!/usr/bin/env python3
"""데이터로 장표용 차트 SVG 만들기 (막대·선). 장표 HTML에 그대로 붙이거나 shot.py로 PNG로 찍는다.

  python3 ppt/tools/chart.py data.csv out.svg --kind bar --x 장애 --y 고객수 --unit 명
  python3 ppt/tools/chart.py data.csv out.svg --kind line --x 시각 --y 실패율 --unit %
  python3 ppt/tools/chart.py data.csv out.svg --kind bar --x 장애 --y 고객수,주문수        # 여러 계열 (최대 3)
  python3 ppt/tools/chart.py data.csv out.svg --kind bar --x 장애 --y 고객수 --color "#C2410C" --dark

규칙(dataviz 스킬): 축은 하나(두 단위를 한 차트에 넣지 않는다), 계열 색은 정해진 순서(파랑·주황·청록),
한 계열이면 범례 없이 포인트 색 하나, 막대 끝 4px 둥글게·막대 사이 2px 틈, 선 2px, 글자는 글 색(계열 색 아님),
값 이름표는 고른 곳만(막대 위 / 선 끝). 데이터에 없는 값은 만들지 않는다.
"""
import argparse, csv, html, math
from pathlib import Path

SERIES = {"light": ["#257de0", "#f47230", "#00b894"], "dark": ["#338ced", "#e76624", "#00a888"]}
INK = {"light": ("#191919", "#666666", "#E6E6E6", "#ffffff"), "dark": ("#efefef", "#9c9c9c", "#383838", "#191919")}


def nice_max(v: float) -> float:
    if v <= 0:
        return 1
    e = 10 ** math.floor(math.log10(v))
    return next(m * e for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if m * e >= v)


def fmt(v: float, unit: str) -> str:
    s = f"{v:,.0f}" if abs(v) >= 100 or v == int(v) else f"{v:,.1f}"
    return s + unit


def chart(rows, x, ys, kind="bar", unit="", title="", W=1200, H=600, color=None, mode="light", font="Noto Sans KR"):
    ink, sub, grid, surf = INK[mode]
    cols = [color] if color and len(ys) == 1 else SERIES[mode][: len(ys)]
    xs = [r[x] for r in rows]
    vals = [[float(str(r[y]).replace(",", "")) for r in rows] for y in ys]
    top = nice_max(max(max(v) for v in vals))
    L, R, T, B = 110, 40, 70 if (title or len(ys) > 1) else 30, 70
    pw, ph = W - L - R, H - T - B
    Y = lambda v: T + ph - v / top * ph
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{font}">',
         f'<rect width="{W}" height="{H}" fill="{surf}"/>']
    if title:
        o.append(f'<text x="{L}" y="36" font-size="28" font-weight="700" fill="{ink}">{html.escape(title)}</text>')
    if len(ys) > 1:  # 범례: 2계열 이상
        lx = W - R
        for y, c in reversed(list(zip(ys, cols))):
            w = 26 + len(y) * 22
            lx -= w + 24
            o.append(f'<rect x="{lx}" y="22" width="16" height="16" rx="3" fill="{c}"/><text x="{lx + 24}" y="37" font-size="22" fill="{sub}">{html.escape(y)}</text>')
    for i in range(5):  # 옅은 눈금선 + 값 축
        v = top * i / 4
        o.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{grid}" stroke-width="{2 if i == 0 else 1}"/>')
        o.append(f'<text x="{L - 14}" y="{Y(v) + 8:.1f}" font-size="22" fill="{sub}" text-anchor="end">{fmt(v, unit)}</text>')
    n = len(xs)
    if kind == "bar":
        band = pw / n
        gw = band * 0.62
        bw = (gw - 2 * (len(ys) - 1)) / len(ys)
        for i, lab in enumerate(xs):
            x0 = L + band * i + (band - gw) / 2
            o.append(f'<text x="{L + band * i + band / 2:.1f}" y="{H - B + 36}" font-size="22" fill="{sub}" text-anchor="middle">{html.escape(str(lab))}</text>')
            for k, (v, c) in enumerate(zip([vv[i] for vv in vals], cols)):
                bx, by = x0 + k * (bw + 2), Y(v)
                h = T + ph - by
                r = min(4, h, bw / 2)
                o.append(f'<path d="M{bx:.1f},{T + ph:.1f} V{by + r:.1f} Q{bx:.1f},{by:.1f} {bx + r:.1f},{by:.1f} H{bx + bw - r:.1f} Q{bx + bw:.1f},{by:.1f} {bx + bw:.1f},{by + r:.1f} V{T + ph:.1f} Z" fill="{c}"/>')
                if len(ys) == 1 or v == max(vals[k]):
                    o.append(f'<text x="{bx + bw / 2:.1f}" y="{by - 12:.1f}" font-size="24" font-weight="700" fill="{ink}" text-anchor="middle">{fmt(v, unit)}</text>')
    else:
        step = pw / max(n - 1, 1)
        every = max(1, math.ceil(n / 8))
        for i, lab in enumerate(xs):
            if i % every == 0 or i == n - 1:
                o.append(f'<text x="{L + step * i:.1f}" y="{H - B + 36}" font-size="22" fill="{sub}" text-anchor="middle">{html.escape(str(lab))}</text>')
        for v, c, y in zip(vals, cols, ys):
            pts = " ".join(f"{L + step * i:.1f},{Y(val):.1f}" for i, val in enumerate(v))
            o.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
            ex, ey = L + step * (n - 1), Y(v[-1])
            o.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="5" fill="{c}" stroke="{surf}" stroke-width="2"/>')
            o.append(f'<text x="{ex - 10:.1f}" y="{ey - 16:.1f}" font-size="24" font-weight="700" fill="{ink}" text-anchor="end">{fmt(v[-1], unit)}</text>')
    o.append("</svg>")
    return "\n".join(o)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv"); ap.add_argument("out")
    ap.add_argument("--kind", choices=["bar", "line"], default="bar")
    ap.add_argument("--x", required=True); ap.add_argument("--y", required=True, help="열 이름, 쉼표로 최대 3개 (같은 단위만)")
    ap.add_argument("--unit", default=""); ap.add_argument("--title", default="")
    ap.add_argument("--size", default="1200x600"); ap.add_argument("--color", help="한 계열일 때 포인트 색")
    ap.add_argument("--dark", action="store_true")
    a = ap.parse_args()
    ys = a.y.split(",")
    if len(ys) > 3:
        raise SystemExit("계열은 3개까지: 나머지는 '기타'로 묶거나 차트를 나눈다")
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8-sig")))
    w, h = (int(v) for v in a.size.split("x"))
    Path(a.out).write_text(chart(rows, a.x, ys, a.kind, a.unit, a.title, w, h, a.color, "dark" if a.dark else "light"), encoding="utf-8")
    print(a.out)
