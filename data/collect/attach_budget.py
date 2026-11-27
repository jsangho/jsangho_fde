"""포함된 공고의 첨부(HWP/HWPX/PDF)에서 예산을 찾아 briefs.jsonl의 budget_krw를 채운다.

- 첨부 주소: 코엑스는 상세 페이지의 직접 다운로드 링크, 문화부는 상세 페이지의 file_download() 인자로
  /servlets/eduport/front/upload/UplDownloadFile 을 호출한다.
- 요청 간격 2초, 동시 요청 1개. 첨부는 임시 파일로 받아 파싱한 뒤 바로 지운다.
- HWP는 hwp5proc xml로 읽는다(표 안의 글자도 포함). PDF는 pypdf.
- 예산 문구(사업예산, 추정가격, 사업비, 계약금액, 예산) 뒤의 금액을 원 단위로 읽는다. 첫 번째 일치를 쓴다.
- 찾지 못하면 budget_krw는 null로 둔다. 추측하지 않는다.
- 결과 근거(첨부 파일명, 주변 문구 80자 이내, 연락처 마스킹)를 budget_source에 남긴다.
실행: venv/bin/python data/collect/attach_budget.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from html import unescape
from pathlib import Path

DATA = Path("/home/sangho/fde/data")
UA = "research-bot/1.0 (public board read-only, 2s delay)"
DELAY = 2.0
HWP5PROC = "/home/sangho/fde/venv/bin/hwp5proc"

KEYS = ["사업예산", "소요예산", "과업예산", "배정예산", "사업비", "계약금액", "추정가격", "예산"]
def _spaced(key):
    # 공고문에는 "추 정 가 격"처럼 글자 사이에 공백이 들어간 경우가 있어 글자마다 공백을 허용한다.
    return r"\s*".join(map(re.escape, key))


BUDGET = re.compile(r"(" + "|".join(_spaced(k) for k in KEYS) + r")\s*[:：]?\s*[^0-9\n]{0,20}?([0-9][0-9 ,]{5,})(?![0-9,])")
PHONE = re.compile(r"0\d{1,2}[-. ]?\d{3,4}[-. ]?\d{4}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


def get(url, data=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def quote_url(url):
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(p.path), urllib.parse.quote(p.query, safe="=&%"), ""))


def coex_attachments(page_html, base):
    out = []
    for href in re.findall(r"href=['\"]([^'\"]+\.(?:hwpx?|pdf|zip))['\"]", page_html, re.I):
        name = urllib.parse.unquote(href.rsplit("/", 1)[-1])
        out.append((urllib.parse.urljoin(base, href), name))
    return list(dict.fromkeys(out))


def mcst_attachments(page_html):
    out = []
    for m in re.finditer(r"file_download\('([^']*)',\s*'([^']*)',\s*'([^']*)'", page_html):
        name_enc, saved, path = m.group(1), m.group(2), m.group(3)
        name = urllib.parse.unquote_plus(name_enc)
        url = "https://www.mcst.go.kr/servlets/eduport/front/upload/UplDownloadFile?" + urllib.parse.urlencode(
            {"pFileName": name, "pRealName": saved, "pPath": path, "pFlag": ""})
        out.append((url, name))
    return list(dict.fromkeys(out))


def text_from_hwp(path):
    xml = subprocess.run([HWP5PROC, "xml", path], capture_output=True, timeout=120).stdout.decode("utf-8", "ignore")
    t = re.sub(r"<[^>]+>", " ", xml)
    return re.sub(r"\s+", " ", unescape(t))


def text_from_pdf(path):
    from pypdf import PdfReader
    return "\n".join((p.extract_text() or "") for p in PdfReader(path).pages)


def find_budget(text):
    best = None
    for m in BUDGET.finditer(text):
        digits = re.sub(r"[ ,]", "", m.group(2))
        if not digits.isdigit() or int(digits) < 100000:
            continue
        label = re.sub(r"\s+", "", m.group(1))
        rank = KEYS.index(label)
        if best is None or rank < best[0]:
            best = (rank, m, int(digits))
        if rank == 0:
            break
    if best is None:
        return None, None
    _, m, value = best
    snippet = text[max(0, m.start() - 20): m.end() + 20]
    snippet = EMAIL.sub("[EMAIL]", PHONE.sub("[PHONE]", snippet))
    return value, snippet[:80]


def fetch_attachment(url, name, tmpdir):
    raw = get(quote_url(url))
    path = Path(tmpdir) / ("att" + Path(name).suffix.lower())
    path.write_bytes(raw)
    del raw
    return path


def expand_zip(path, tmpdir):
    """zip 첨부는 풀어서 안의 hwp/hwpx/pdf만 돌려준다. 풀어 둔 파일은 호출한 쪽에서 지운다."""
    import zipfile
    out = []
    with zipfile.ZipFile(path) as z:
        for i, info in enumerate(z.infolist()):
            ext = Path(info.filename).suffix.lower()
            if ext in (".hwp", ".hwpx", ".pdf") and not info.is_dir():
                target = Path(tmpdir) / f"zip{i}{ext}"
                target.write_bytes(z.read(info))
                out.append(target)
    path.unlink(missing_ok=True)
    return out


def main():
    briefs = [json.loads(l) for l in (DATA / "briefs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    raws = {json.loads(l)["url"]: json.loads(l) for l in (DATA / "raw_notices.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    fails = []
    scratch = tempfile.mkdtemp(prefix="att_", dir="/tmp/claude-1000/-home-sangho-fde/4a616174-5627-472a-aa32-8fe3596186c6/scratchpad")
    for b in briefs:
        url = b["source_url"]
        src = b.get("source")
        found = None
        try:
            page = get(url).decode("utf-8", "ignore")
            time.sleep(DELAY)
            atts = mcst_attachments(page) if src == "mcst_bid" else coex_attachments(page, url)
            if not atts:
                fails.append({"url": url, "reason": "첨부 목록을 찾지 못함"})
            for att_url, name in atts:
                if name.lower().endswith((".hwp", ".hwpx")) and src != "mcst_bid" and False:
                    continue
                try:
                    p = fetch_attachment(att_url, name, scratch)
                    time.sleep(DELAY)
                    targets = expand_zip(p, scratch) if p.suffix == ".zip" else [p]
                    for t_path in targets:
                        txt = text_from_hwp(str(t_path)) if t_path.suffix in (".hwp", ".hwpx") else text_from_pdf(str(t_path))
                        value, snip = find_budget(txt)
                        t_path.unlink(missing_ok=True)
                        if value:
                            found = (value, name + (f" > {t_path.name}" if p.suffix == ".zip" else ""), snip)
                            break
                    if found:
                        break
                except Exception as e:
                    fails.append({"url": att_url, "reason": f"첨부 처리 실패: {type(e).__name__}"})
                    time.sleep(DELAY)
        except Exception as e:
            fails.append({"url": url, "reason": f"상세 페이지 실패: {type(e).__name__}"})
        if found:
            b["output"]["budget_krw"] = found[0]
            b["output"]["budget_source"] = {"file": found[1], "snippet": found[2]}
            print("budget", found[0], b["title"][:40], flush=True)
        else:
            b["output"]["budget_krw"] = None
            print("none  ", b["title"][:40], flush=True)
    (DATA / "briefs.jsonl").write_text("\n".join(json.dumps(b, ensure_ascii=False) for b in briefs) + "\n", encoding="utf-8")
    with (DATA / "failed.jsonl").open("a", encoding="utf-8") as f:
        for x in fails:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    for p in Path(scratch).glob("*"):
        p.unlink(missing_ok=True)
    os.rmdir(scratch)
    print("done", sum(1 for b in briefs if b["output"].get("budget_krw")), "of", len(briefs))


if __name__ == "__main__":
    main()
