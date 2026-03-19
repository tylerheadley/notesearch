"""PDF parsing: PyMuPDF for digital, Mathpix for scanned/handwritten."""
import hashlib
import json
import time
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF

from src.config import (
    CACHE_DIR, MAX_PDF_PAGES, MAX_PDF_SIZE_MB,
    SCANNED_CHARS_PER_PAGE_THRESHOLD,
    MATHPIX_APP_ID, MATHPIX_APP_KEY,
)


def _file_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    h.update(str(file_path).encode())
    return h.hexdigest()


def _cache_path(file_path: Path) -> Path:
    return CACHE_DIR / f"{_file_sha256(file_path)}.json"


def _load_cache(file_path: Path) -> Optional[str]:
    cp = _cache_path(file_path)
    if cp.exists():
        data = json.loads(cp.read_text())
        return data.get("mmd")
    return None


def _save_cache(file_path: Path, mmd: str) -> None:
    cp = _cache_path(file_path)
    cp.write_text(json.dumps({"mmd": mmd, "source": str(file_path)}))


def _is_scanned(doc: fitz.Document) -> bool:
    """Heuristic: average text chars per page across first 5 pages."""
    pages_to_check = min(5, len(doc))
    if pages_to_check == 0:
        return True
    total_chars = sum(len(doc[i].get_text()) for i in range(pages_to_check))
    avg = total_chars / pages_to_check
    return avg < SCANNED_CHARS_PER_PAGE_THRESHOLD


def _extract_with_pymupdf(doc: fitz.Document) -> list[tuple[int, str]]:
    """Return list of (page_num, text) for each page."""
    pages = []
    for i in range(min(len(doc), MAX_PDF_PAGES)):
        text = doc[i].get_text()
        if text.strip():
            pages.append((i + 1, text))
    return pages


def _extract_with_mathpix(file_path: Path) -> Optional[str]:
    """Send PDF to Mathpix and return MMD string. Checks cache first."""
    cached = _load_cache(file_path)
    if cached is not None:
        return cached

    if not MATHPIX_APP_ID or not MATHPIX_APP_KEY:
        print(f"  [WARNING] Mathpix credentials not set; skipping OCR for {file_path.name}")
        return None

    try:
        import mpxpy
        client = mpxpy.MathpixClient(app_id=MATHPIX_APP_ID, app_key=MATHPIX_APP_KEY)

        print(f"  [Mathpix] Uploading {file_path.name}...")
        # pdf_new uploads the PDF and requests MMD conversion
        pdf = client.pdf_new(file_path=str(file_path), convert_to_mmd=True)

        # Wait for processing to complete (polls internally)
        pdf.wait_until_complete()

        mmd = pdf.to_mmd_text()
        if mmd:
            _save_cache(file_path, mmd)
            return mmd

        print(f"  [Mathpix] Empty result for {file_path.name}")
        return None

    except ImportError:
        print("  [WARNING] mpxpy not installed; skipping Mathpix OCR")
        return None
    except Exception as e:
        print(f"  [WARNING] Mathpix failed for {file_path.name}: {e}")
        return None


def parse_pdf(file_path: Path) -> tuple[list[tuple[int, str]], bool]:
    """
    Parse a PDF file.

    Returns:
        (pages, is_ocr) where pages is [(page_num, text), ...] and
        is_ocr indicates whether Mathpix was used.
    """
    # Size check
    size_mb = file_path.stat().st_size / (1024 * 1024)
    if size_mb > MAX_PDF_SIZE_MB:
        print(f"  [SKIP] PDF too large ({size_mb:.1f} MB): {file_path.name}")
        return [], False

    try:
        doc = fitz.open(str(file_path))
    except Exception as e:
        print(f"  [WARNING] Could not open PDF {file_path.name}: {e}")
        return [], False

    if len(doc) == 0:
        return [], False

    if _is_scanned(doc):
        mmd = _extract_with_mathpix(file_path)
        if mmd:
            # Return as single "page" 0 with full MMD text
            return [(0, mmd)], True
        # Fallback: try PyMuPDF anyway
        return _extract_with_pymupdf(doc), False

    return _extract_with_pymupdf(doc), False
