#!/usr/bin/env python3
"""발표 시간 계산과 대본: 장마다 발표 노트(<aside>) 글자 수로 말하는 시간을 재고, 대본 파일을 만든다.

  python3 ppt/tools/talk.py <project 폴더> --minutes 10            # 장별 시간표 + 넘으면 경고
  python3 ppt/tools/talk.py <project 폴더> --script out/script.md   # 대본(마크다운) 저장
  python3 ppt/tools/talk.py <폴더> --plain                          # HTML 파일들(각 파일 한 장)

말하기 속도 기본 분당 280자(공백 빼고, 발표 속도 기준). 사람마다 다르니 한 번 소리 내 읽어 보고 --rate로 맞춘다.
장 넘김·시연은 --extra "demo=90"처럼 장 id별 추가 초를 준다.
"""
import argparse, html, json, re
from pathlib import Path


def slides(project: Path, plain: bool):
    if plain:
        return [(p.stem, p.read_text(encoding="utf-8")) for p in sorted(project.glob("*.html"))]
    order = json.loads((project / "deck.json").read_text(encoding="utf-8"))["order"]
    return [(i, (project / "slides" / f"{i}.html").read_text(encoding="utf-8")) for i in order]


def text(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("--plain", action="store_true")
    ap.add_argument("--rate", type=int, default=280, help="분당 글자 수(공백 제외)")
    ap.add_argument("--minutes", type=float, help="목표 시간(분)")
    ap.add_argument("--extra", action="append", default=[], help="id=초 (시연 등)")
    ap.add_argument("--script", help="대본 저장 경로(.md)")
    a = ap.parse_args()
    extra = {k: float(v) for k, v in (e.split("=") for e in a.extra)}
    rows, total, md = [], 0.0, ["# 발표 대본", ""]
    for n, (sid, src) in enumerate(slides(Path(a.project), a.plain), 1):
        m = re.search(r"<aside[^>]*>(.*?)</aside>", src, re.S)
        note = text(m.group(1)) if m else ""
        title = text((re.search(r"<h[12][^>]*>(.*?)</h[12]>", src, re.S) or [None, sid])[1])
        chars = len(re.sub(r"\s", "", note))
        sec = chars / a.rate * 60 + extra.get(sid, 0) + (5 if note else 0)  # 넘김·숨 5초
        total += sec
        warn = " · 노트 없음" if not note else " · 길다(90초+)" if sec > 90 else ""
        rows.append(f"{n:2d}. {sid:<12} {chars:4d}자 {sec:5.0f}초  누적 {total/60:4.1f}분{warn}")
        md += [f"## {n}. {title}", f"*약 {sec:.0f}초 · 누적 {total/60:.1f}분*", "", note or "(노트 없음)", ""]
    print("\n".join(rows))
    print(f"\n합계 약 {total/60:.1f}분 (분당 {a.rate}자)")
    if a.minutes:
        d = total / 60 - a.minutes
        print(f"목표 {a.minutes:g}분 → " + (f"{d:.1f}분 넘음: 긴 장부터 줄이기" if d > 0.2 else "맞음" if d > -1 else f"{-d:.1f}분 남음"))
    if a.script:
        Path(a.script).parent.mkdir(parents=True, exist_ok=True)
        Path(a.script).write_text("\n".join(md), encoding="utf-8")
        print(a.script)


if __name__ == "__main__":
    main()
