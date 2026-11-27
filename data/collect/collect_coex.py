"""코엑스 입찰공고 수집 (공개 게시판, robots.txt 허용: /wp-admin/만 금지).

- 목록: https://www.coex.co.kr/guide/notification/coex-bid/?var_page=N (N=1..)
- 상세: 목록의 PostNoticeItem-link 주소 (https://www.coex.co.kr/bidding/<slug>/)
- 요청 간격 2초, 동시 요청 1개. 제목 키워드로 필터.
- 담당자 이름·전화·이메일 마스킹 후 저장, 원본 저장 안 함.
  첨부 PDF는 텍스트 추출 후 메모리에서 버린다. HWP/HWPX는 파서가 없어 failed.jsonl로 보낸다.
출력: data/raw_notices.jsonl (source=coex_bid 추가), data/failed.jsonl (추가)
"""

import io
import json
import re
import sys
import time
import urllib.request
from html import unescape
from pathlib import Path
from urllib.parse import urljoin

LIST = "https://www.coex.co.kr/guide/notification/coex-bid/?var_page={}"
OUT = Path("/home/sangho/fde/data")
KEYWORDS = ["행사", "대행", "축제", "개막식", "오프닝", "전시 연출", "기념식", "공연", "무대", "소액수의 견적"]
UA = "research-bot/1.0 (public board read-only, 2s delay)"
DELAY = 2.0
TARGET = int(sys.argv[1]) if len(sys.argv) > 1 else 10
MAX_PAGES = int(sys.argv[2]) if len(sys.argv) > 2 else 20

PHONE = re.compile(r"0\d{1,2}[-. ]?\d{3,4}[-. ]?\d{4}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
NAME = re.compile(r"(담당자|담당|성명|직원명|책임자)\s*[:：]?\s*([가-힣]{2,4})(?=[\s,)）(]|$)")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def fetch(url):
    return get(url).decode("utf-8", "ignore")


def text_of(html):
    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    t = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", unescape(t)).strip()


def mask(t):
    t = EMAIL.sub("[EMAIL]", t)
    t = PHONE.sub("[PHONE]", t)
    return NAME.sub(lambda m: f"{m.group(1)} [NAME]", t)


def list_items(page):
    html = fetch(LIST.format(page))
    items = re.findall(
        r"href='(https://www\.coex\.co\.kr/bidding/[^']+)'[^>]*class='PostNoticeItem-link'.*?"
        r"PostNoticeItemTitle-tit'>(.*?)</span>", html, re.S)
    return [(urljoin(LIST, u), unescape(re.sub(r"<[^>]+>", "", t)).strip()) for u, t in items]


def body_after_title(t, title):
    """상세 페이지는 메뉴 → '입찰공고 <제목> <날짜>' → 본문 순서다. 제목 뒤 날짜 다음부터를 본문으로 본다."""
    for m in re.finditer(re.escape(title[:12]), t):
        tail = re.match(r"[^\n]{0,%d}?\s*(20\d{2}\.\d{2}\.\d{2})\s*" % (len(title) + 5 - 12), t[m.end():])
        if tail:
            return t[m.end() + tail.end():]
    return t


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    got, fails = [], []
    seen = set()
    for page in range(1, MAX_PAGES + 1):
        if len(got) >= TARGET:
            break
        try:
            items = list_items(page)
        except Exception as e:
            fails.append({"page": page, "reason": f"목록 실패: {type(e).__name__}"})
            break
        time.sleep(DELAY)
        if not items:
            break
        for url, title in items:
            if len(got) >= TARGET:
                break
            if url in seen or not any(k in title for k in KEYWORDS):
                continue
            seen.add(url)
            try:
                html = fetch(url)
            except Exception as e:
                fails.append({"url": url, "reason": f"상세 실패: {type(e).__name__}"})
                time.sleep(DELAY)
                continue
            time.sleep(DELAY)
            body = body_after_title(text_of(html), title)
            date = (re.search(r"(20\d{2}[-.]\d{2}[-.]\d{2})", body) or [None, None])[1]
            files = list(dict.fromkeys(
                unescape(urljoin(url, h)) for h in re.findall(r'href="([^"]+\.(?:pdf|hwp|hwpx))"', html, re.I)))
            rec = {"source": "coex_bid", "url": url, "title": title, "date": date,
                   "keywords": [k for k in KEYWORDS if k in title], "body": mask(body)[:4000],
                   "license": "게시물 확인 필요", "collected_at": time.strftime("%Y-%m-%d")}
            for f in files:
                if f.lower().endswith(".pdf"):
                    try:
                        raw = get(f)
                        time.sleep(DELAY)
                        from pypdf import PdfReader
                        txt = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(raw)).pages)
                        del raw
                        if txt.strip():
                            rec["attachment_text"] = rec.get("attachment_text", "") + mask(txt)[:4000]
                        else:
                            fails.append({"url": f, "reason": "pdf 텍스트 없음"})
                    except Exception as e:
                        fails.append({"url": f, "reason": f"pdf 처리 실패: {type(e).__name__}"})
                else:
                    fails.append({"url": f, "reason": "hwp/hwpx 파서 없음"})
            got.append(rec)
            print(f"hit p{page} {title[:50]}", flush=True)
    with (OUT / "raw_notices.jsonl").open("a", encoding="utf-8") as fo:
        for r in got:
            fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (OUT / "failed.jsonl").open("a", encoding="utf-8") as fo:
        for r in fails:
            fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"done: hits {len(got)}, failed {len(fails)}")


if __name__ == "__main__":
    main()
