"""청킹 공용 함수: 고정 길이, 재귀 분할, 조(제n조) 단위 분할, 규칙 기반 메타데이터.

LLM은 쓰지 않는다. 메타데이터는 정규식과 PDF 목차(북마크)로만 만든다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from langchain_text_splitters import RecursiveCharacterTextSplitter

HERE = Path(__file__).resolve().parent
MD_DIR = HERE / "md"
PDF_PATH = HERE.parent / "pdf_parser_compare" / "data" / "policy.pdf"

CHUNK_SIZE = 200
OVERLAP = 40

# 줄 맨 앞의 '제n조' (선택적으로 '## ' 같은 Markdown 제목 기호 뒤). 조의 가지번호(제2조의4)도 허용.
ARTICLE_LINE = re.compile(r"^(?:#+\s*)?(제\s*\d+\s*조(?:\s*의\s*\d+)?)", re.MULTILINE)
# 조항 번호 뒤에 붙는 제목 (줄 끝까지). 따옴표와 Markdown 기호는 정리한다.
ARTICLE_TITLE = re.compile(r"^(?:#+\s*)?(제\s*\d+\s*조(?:\s*의\s*\d+)?)\s*(.*)$", re.MULTILINE)


# ---- 청크 구조 -----------------------------------------------------------

@dataclass
class Chunk:
    text: str
    start: int  # 원문(결합 텍스트) 안의 시작 위치


# ---- 1. 고정 길이 -------------------------------------------------------

def fixed_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = OVERLAP) -> list[Chunk]:
    """size자씩 자르고 overlap자씩 겹친다(한 칸 이동은 size-overlap)."""
    step = size - overlap
    out: list[Chunk] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        out.append(Chunk(text[start:end], start))
        if end == len(text):
            break
        start += step
    return out


# ---- 2. 재귀 분할 ------------------------------------------------------

def recursive_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = OVERLAP) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap)
    out: list[Chunk] = []
    cursor = 0
    for piece in splitter.split_text(text):
        # 분할기는 앞뒤 공백을 떼므로 원문에서 위치를 다시 찾는다.
        pos = text.find(piece, max(cursor - overlap, 0))
        if pos < 0:
            pos = cursor
        out.append(Chunk(piece, pos))
        cursor = pos + 1
    return out


# ---- 3. 문서 구조(조 단위) ------------------------------------------------

def article_starts(text: str) -> list[int]:
    return [m.start() for m in ARTICLE_LINE.finditer(text)]


def structure_chunks(text: str) -> list[Chunk]:
    """줄 맨 앞 '제n조'가 나올 때마다 자른다. 첫 조문 앞 글은 별도 청크로 둔다."""
    starts = article_starts(text)
    bounds = ([0] if not starts or starts[0] > 0 else []) + starts
    out: list[Chunk] = []
    for i, s in enumerate(bounds):
        e = bounds[i + 1] if i + 1 < len(bounds) else len(text)
        piece = text[s:e].strip()
        if piece:
            out.append(Chunk(piece, s))
    return out


# ---- 메타데이터 (규칙 기반) -------------------------------------------------

def load_sections() -> list[tuple[int, str]]:
    """PDF 목차에서 '제n관' 항목을 (시작 쪽, 이름) 목록으로 만든다. 쪽은 1-based."""
    doc = pymupdf.open(PDF_PATH)
    toc = doc.get_toc()
    doc.close()
    sections = [(page, title.strip()) for _lvl, title, page in toc if re.match(r"제\s*\d+\s*관", title.strip())]
    return sorted(sections)


SECTIONS = load_sections()


def section_for_page(page: int) -> str:
    """시작 쪽이 page 이하인 마지막 '관'을 쓴다. 없으면 빈 문자열."""
    name = ""
    for start, title in SECTIONS:
        if start <= page:
            name = title
    return name


def clause_label(heading_line: str) -> str:
    """'## 제2조의4 "치아관련 질병"...' -> '제2조의4 치아관련 질병...' (번호와 제목)."""
    m = ARTICLE_TITLE.match(heading_line.strip())
    if not m:
        return ""
    num = re.sub(r"\s+", "", m.group(1))  # '제2조의4'
    title = m.group(2)
    title = title.replace("#", "").replace('"', "").replace("“", "").replace("”", "")
    title = re.sub(r"\s+", " ", title).strip()
    return f"{num} {title}".strip()


def clause_at(text: str, pos: int) -> str:
    """pos 이전에 있는 마지막 '제n조' 줄의 조항 라벨. 없으면 빈 문자열(알 수 없음)."""
    label = ""
    for m in ARTICLE_LINE.finditer(text):
        if m.start() > pos:
            break
        line_end = text.find("\n", m.start())
        line = text[m.start(): line_end if line_end >= 0 else len(text)]
        label = clause_label(line)
    return label


def page_at(page_offsets: list[tuple[int, int]], pos: int) -> int:
    """page_offsets: [(시작 위치, 쪽)] 목록. pos가 속한 쪽."""
    page = page_offsets[0][1]
    for start, p in page_offsets:
        if start <= pos:
            page = p
    return page


def load_pages(pages: range) -> tuple[str, list[tuple[int, int]]]:
    """md/pNNN.md를 이어 붙이고, 각 쪽이 시작하는 위치를 같이 돌려준다."""
    parts: list[str] = []
    offsets: list[tuple[int, int]] = []
    pos = 0
    for p in pages:
        body = (MD_DIR / f"p{p:03d}.md").read_text(encoding="utf-8").strip()
        offsets.append((pos, p))
        parts.append(body)
        pos += len(body) + 2  # "\n\n" 구분자
    return "\n\n".join(parts), offsets


def metadata_for(text: str, chunk: Chunk, offsets: list[tuple[int, int]]) -> dict:
    page = page_at(offsets, chunk.start)
    return {
        "page": page,
        "section": section_for_page(page),
        "clause": clause_at(text, chunk.start),
        "chars": len(chunk.text),
    }
