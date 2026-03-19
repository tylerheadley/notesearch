"""Chunking strategies for different content types."""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from src.config import (
    PROSE_CHUNK_TOKENS, PROSE_CHUNK_OVERLAP,
    MATH_CHUNK_TOKENS, MATH_CHUNK_OVERLAP,
    CODE_CHUNK_MAX_LINES, CHARS_PER_TOKEN, MATH_COURSE_PREFIXES,
)


@dataclass
class Chunk:
    chunk_id: str
    text: str
    file_path: str
    course: str
    semester: str
    source_type: str
    ext: str
    page_number: int
    is_ocr: bool
    chunk_index: int


def _make_chunk_id(file_path: Path, chunk_index: int, page: int = 0) -> str:
    h = hashlib.sha256(f"{file_path}:p{page}:c{chunk_index}".encode())
    return h.hexdigest()


def _token_count(text: str) -> int:
    return len(text) // CHARS_PER_TOKEN


def _split_prose(text: str, max_tokens: int, overlap_tokens: int) -> list[str]:
    """Split text into overlapping chunks, preferring paragraph breaks."""
    max_chars = max_tokens * CHARS_PER_TOKEN
    overlap_chars = overlap_tokens * CHARS_PER_TOKEN

    if len(text) <= max_chars:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = start + max_chars
        if end >= len(text):
            chunks.append(text[start:])
            break

        # Try to break on paragraph boundary
        break_pos = text.rfind("\n\n", start, end)
        if break_pos == -1 or break_pos <= start:
            # Try sentence boundary
            break_pos = text.rfind(". ", start, end)
        if break_pos == -1 or break_pos <= start:
            # Hard break at char boundary
            break_pos = end

        chunk = text[start:break_pos].strip()
        if chunk:
            chunks.append(chunk)
        start = max(start + 1, break_pos - overlap_chars)

    return [c for c in chunks if c.strip()]


def _split_code_by_functions(text: str, ext: str) -> list[str]:
    """Split code on top-level function/class boundaries."""
    patterns = {
        ".py": re.compile(r"^(def |class )", re.MULTILINE),
        ".java": re.compile(r"^(public|private|protected|class|interface|enum)\s", re.MULTILINE),
        ".R": re.compile(r"^\w+\s*<-\s*function\s*\(", re.MULTILINE),
        ".Rmd": re.compile(r"^\w+\s*<-\s*function\s*\(", re.MULTILINE),
        ".cpp": re.compile(r"^(\w[\w\s\*]+)\s+\w+\s*\(", re.MULTILINE),
        ".c": re.compile(r"^(\w[\w\s\*]+)\s+\w+\s*\(", re.MULTILINE),
    }

    pattern = patterns.get(ext)
    if not pattern:
        return [text]

    matches = list(pattern.finditer(text))
    if not matches:
        return [text]

    chunks = []
    for i, match in enumerate(matches):
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

    # Include any preamble before first match
    preamble = text[:matches[0].start()].strip()
    if preamble:
        chunks.insert(0, preamble)

    return chunks or [text]


def chunk_prose(
    text: str,
    file_path: Path,
    course: str,
    semester: str,
    source_type: str,
    ext: str,
    page_number: int = 0,
    is_ocr: bool = False,
    course_prefix_override: Optional[str] = None,
) -> list[Chunk]:
    """Chunk prose text (essays, docx, md, txt, PDF pages)."""
    is_math_course = course.upper().startswith(MATH_COURSE_PREFIXES)

    if is_math_course or course_prefix_override:
        max_tokens = MATH_CHUNK_TOKENS
        overlap = MATH_CHUNK_OVERLAP
        prefix = f"[Course: {course}]\n"
    else:
        max_tokens = PROSE_CHUNK_TOKENS
        overlap = PROSE_CHUNK_OVERLAP
        prefix = ""

    text_with_prefix = prefix + text if prefix else text
    raw_chunks = _split_prose(text_with_prefix, max_tokens, overlap)

    chunks = []
    for i, raw in enumerate(raw_chunks):
        if not raw.strip():
            continue
        idx = len(chunks)
        chunks.append(Chunk(
            chunk_id=_make_chunk_id(file_path, idx, page_number),
            text=raw,
            file_path=str(file_path),
            course=course,
            semester=semester,
            source_type=source_type,
            ext=ext,
            page_number=page_number,
            is_ocr=is_ocr,
            chunk_index=idx,
        ))

    return chunks


def chunk_code(
    text: str,
    file_path: Path,
    course: str,
    semester: str,
    source_type: str,
    ext: str,
) -> list[Chunk]:
    """Chunk code files. Small files = 1 chunk; larger = split by function."""
    lines = text.splitlines()

    if len(lines) <= CODE_CHUNK_MAX_LINES:
        raw_chunks = [text]
    else:
        raw_chunks = _split_code_by_functions(text, ext)
        # Further split any chunk that's still very large
        expanded = []
        for chunk in raw_chunks:
            if len(chunk.splitlines()) > CODE_CHUNK_MAX_LINES * 2:
                expanded.extend(_split_prose(chunk, PROSE_CHUNK_TOKENS, PROSE_CHUNK_OVERLAP))
            else:
                expanded.append(chunk)
        raw_chunks = expanded

    chunks = []
    for i, raw in enumerate(raw_chunks):
        if not raw.strip():
            continue
        chunks.append(Chunk(
            chunk_id=_make_chunk_id(file_path, i),
            text=raw,
            file_path=str(file_path),
            course=course,
            semester=semester,
            source_type=source_type,
            ext=ext,
            page_number=0,
            is_ocr=False,
            chunk_index=i,
        ))

    return chunks


def chunk_notebook_blocks(
    blocks: list[str],
    file_path: Path,
    course: str,
    semester: str,
    source_type: str,
) -> list[Chunk]:
    """One chunk per logical notebook cell block."""
    chunks = []
    for i, block in enumerate(blocks):
        if not block.strip():
            continue
        chunks.append(Chunk(
            chunk_id=_make_chunk_id(file_path, i),
            text=block,
            file_path=str(file_path),
            course=course,
            semester=semester,
            source_type=source_type,
            ext=".ipynb",
            page_number=0,
            is_ocr=False,
            chunk_index=i,
        ))
    return chunks
