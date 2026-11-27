"""문화체육관광부 입찰공고 수집 (공개 게시판, robots.txt 허용 범위).

- 최근 pSeq부터 역순으로 순회, 요청 간격 2초, 동시 요청 1개.
- 제목·본문에 필터 키워드가 있는 공고만 저장.
- 담당자 이름, 전화, 이메일은 마스킹한 뒤에만 저장한다. 원본 텍스트는 저장하지 않는다.
- 첨부: PDF가 있으면 텍스트 추출 후 임시 파일 삭제. HWP/HWPX는 파서가 없어 failed.jsonl로 보낸다.
출력: data/raw_notices.jsonl, data/failed.jsonl
"""

import json, re, sys, time, tempfile, os
from html import unescape
from pathlib import Path
from urllib.parse import urljoin
import urllib.request

BASE = "https://www.mcst.go.kr"
VIEW = BASE + "/site/s_notice/notice/bidView.jsp?pSeq={}"
OUT = Path("/home/sangho/fde/data")
KEYWORDS = ["행사", "대행", "축제", "개막식", "오프닝", "전시 연출", "기념식", "공연", "무대", "소액수의 견적", "전시"]
UA = "research-bot/1.0 (public board read-only, 2s delay)"
DELAY = 2.0
TARGET = int(sys.argv[1]) if len(sys.argv) > 1 else 10
START = int(sys.argv[2]) if len(sys.argv) > 2 else 19000
MAX_SCAN = int(sys.argv[3]) if len(sys.argv) > 3 else 400

PHONE = re.compile(r"0\d{1,2}[-. ]?\d{3,4}[-. ]?\d{4}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
NAME = re.compile(r"(담당자|담당|성명|직원명|책임자)\s*[:：]?\s*([가-힣]{2,4})(?=[\s,)）(]|$)")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def text_of(html: str) -> str:
    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    t = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", unescape(t)).strip()


def mask(t: str) -> str:
    t = EMAIL.sub("[EMAIL]", t)
    t = PHONE.sub("[PHONE]", t)
    t = NAME.sub(lambda m: f"{m.group(1)} [NAME]", t)
    return t


def pdf_text(data: bytes) -> str | None:
    try:
        from pypdf import PdfReader
        import io
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages)
    except Exception:
        return None


def process(seq: int, html: str):
    m = re.search(r"<title>(.*?)</title>", html, re.S)
    title_raw = unescape(m.group(1).strip()) if m else ""
    title = re.sub(r"^알림 - 입찰정보 - ", "", title_raw).replace(" | 문화체육관광부", "").strip()
    body = text_of(html)
    # 메뉴 문구가 본문에 섞이므로, 제목이 처음 나오는 뒤부터를 본문으로 본다.
    key = title[:10]
    i = body.find("목록 " + key) if len(key) >= 6 else -1
    if i < 0:
        i = body.find(key) if len(key) >= 6 else -1
    if i >= 0:
        body = body[i:]
    else:
        j = body.find("목록 ")
        body = body[j:] if j >= 0 else body
    date = (re.search(r"(20\d{2}[-.]\d{2}[-.]\d{2})", body) or [None, None])[1]
    hit = [k for k in KEYWORDS if k in title]  # 필터는 제목 기준
    if not hit:
        return None, []
    attachments = []
    for href in re.findall(r'href="([^"]*(?:fileDownload|attach|download)[^"]*)"', html):
        attachments.append(unescape(urljoin(BASE, href)))
    attachments = list(dict.fromkeys(attachments))
    rec = {
        "source": "mcst_bid", "pSeq": seq, "url": VIEW.format(seq), "title": title,
        "date": date, "keywords": hit, "body": mask(body)[:4000],
        "license": "공공누리 유형은 게시물 확인 필요", "collected_at": time.strftime("%Y-%m-%d"),
    }
    fails = []
    for a in attachments:
        if a.lower().endswith(".pdf") or ".pdf" in a.lower():
            try:
                data = fetch(a)
                time.sleep(DELAY)
                txt = pdf_text(data)
                del data
                if txt:
                    rec.setdefault("attachment_text", "")
                    rec["attachment_text"] += mask(txt)[:4000]
                else:
                    fails.append({"url": a, "reason": "pdf 텍스트 없음 (스캔본일 수 있음)"})
            except Exception as e:
                fails.append({"url": a, "reason": f"다운로드 실패: {type(e).__name__}"})
        elif re.search(r"\.hwpx?($|[?&])", a.lower()):
            fails.append({"url": a, "reason": "hwp/hwpx 파서 없음"})
    return rec, fails


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    got, fails = [], []
    seq = START
    scanned = 0
    while len(got) < TARGET and scanned < MAX_SCAN and seq > 0:
        try:
            html = fetch(VIEW.format(seq)).decode("utf-8", "ignore")
            rec, f = process(seq, html)
            if rec:
                got.append(rec)
                print(f"hit {seq} {rec['title'][:50]}", flush=True)
            for x in f:
                x["pSeq"] = seq
                fails.append(x)
        except Exception as e:
            fails.append({"pSeq": seq, "reason": f"페이지 실패: {type(e).__name__}"})
        scanned += 1
        seq -= 1
        time.sleep(DELAY)
    with (OUT / "raw_notices.jsonl").open("a", encoding="utf-8") as fo:
        for r in got:
            fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (OUT / "failed.jsonl").open("a", encoding="utf-8") as fo:
        for r in fails:
            fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"done: scanned {scanned}, hits {len(got)}, failed {len(fails)}")


if __name__ == "__main__":
    main()
