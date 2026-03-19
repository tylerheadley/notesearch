"""Orchestrates the full ingestion pipeline with incremental updates."""
import json
import os
import time
from pathlib import Path
from typing import Optional

from src.config import INDEX_STATE_PATH, NOTES_DIR
from src.embeddings.embedder import Embedder
from src.ingest.chunker import (
    Chunk, chunk_code, chunk_notebook_blocks, chunk_prose,
)
from src.ingest.code_parser import parse_code
from src.ingest.doc_parser import parse_docx
from src.ingest.file_scanner import FileRecord, scan_notes
from src.ingest.notebook_parser import parse_notebook
from src.ingest.pdf_parser import parse_pdf
from src.ingest.text_parser import parse_text
from src.store.vector_store import VectorStore

CODE_EXTENSIONS = {".py", ".java", ".R", ".sql", ".pl", ".Rmd", ".c", ".cpp", ".h", ".sh"}


def _load_state() -> dict:
    if INDEX_STATE_PATH.exists():
        return json.loads(INDEX_STATE_PATH.read_text())
    return {}


def _save_state(state: dict) -> None:
    INDEX_STATE_PATH.write_text(json.dumps(state, indent=2))


def _get_mtime(path: Path) -> float:
    return path.stat().st_mtime


def _parse_file(record: FileRecord) -> list[Chunk]:
    """Parse a FileRecord into a list of Chunks."""
    ext = record.ext.lower()
    path = record.path

    try:
        if ext == ".pdf":
            pages, is_ocr = parse_pdf(path)
            chunks = []
            for page_num, text in pages:
                if text.strip():
                    chunks.extend(chunk_prose(
                        text=text,
                        file_path=path,
                        course=record.course,
                        semester=record.semester,
                        source_type=record.source_type,
                        ext=ext,
                        page_number=page_num,
                        is_ocr=is_ocr,
                    ))
            return chunks

        elif ext == ".ipynb":
            blocks = parse_notebook(path)
            return chunk_notebook_blocks(
                blocks=blocks,
                file_path=path,
                course=record.course,
                semester=record.semester,
                source_type=record.source_type,
            )

        elif ext in CODE_EXTENSIONS:
            text = parse_code(path)
            return chunk_code(
                text=text,
                file_path=path,
                course=record.course,
                semester=record.semester,
                source_type=record.source_type,
                ext=ext,
            )

        elif ext == ".docx":
            text = parse_docx(path)
            if text:
                return chunk_prose(
                    text=text,
                    file_path=path,
                    course=record.course,
                    semester=record.semester,
                    source_type=record.source_type,
                    ext=ext,
                )

        elif ext in {".txt", ".md"}:
            text = parse_text(path)
            if text.strip():
                return chunk_prose(
                    text=text,
                    file_path=path,
                    course=record.course,
                    semester=record.semester,
                    source_type=record.source_type,
                    ext=ext,
                )

    except Exception as e:
        print(f"  [ERROR] Failed to parse {path.name}: {e}")

    return []


def run(
    dry_run: bool = False,
    force: bool = False,
    notes_dir: Path = NOTES_DIR,
    progress_callback=None,
) -> dict:
    """
    Run incremental ingestion.

    Args:
        dry_run: scan and report without indexing
        force: re-index all files regardless of mtime
        notes_dir: root directory to scan
        progress_callback: optional callable(status_str) for UI updates

    Returns:
        summary dict with counts
    """
    def log(msg):
        print(msg)
        if progress_callback:
            progress_callback(msg)

    log("Loading index state...")
    state = _load_state()
    store = VectorStore()
    embedder = Embedder()

    # Scan all files
    log("Scanning notes directory...")
    all_records = list(scan_notes(notes_dir))
    scanned_paths = {str(r.path) for r in all_records}

    counts = {"new": 0, "updated": 0, "deleted": 0, "skipped": 0, "errors": 0}

    # Detect deleted files
    deleted_paths = [p for p in state if p not in scanned_paths]
    for path_str in deleted_paths:
        log(f"  [DELETE] {Path(path_str).name}")
        if not dry_run:
            old_chunk_ids = state[path_str].get("chunk_ids", [])
            if old_chunk_ids:
                store.delete_chunks(old_chunk_ids)
            del state[path_str]
        counts["deleted"] += 1

    # Process each file
    total = len(all_records)
    for idx, record in enumerate(all_records):
        path_str = str(record.path)
        mtime = _get_mtime(record.path)
        existing = state.get(path_str, {})

        if not force and existing and existing.get("mtime") == mtime:
            counts["skipped"] += 1
            continue

        action = "UPDATE" if existing else "NEW"
        log(f"  [{action}] ({idx+1}/{total}) {record.course}/{record.path.name}")

        if dry_run:
            if action == "NEW":
                counts["new"] += 1
            else:
                counts["updated"] += 1
            continue

        # Delete old chunks if updating
        if existing and existing.get("chunk_ids"):
            store.delete_chunks(existing["chunk_ids"])

        # Parse and chunk
        chunks = _parse_file(record)
        if not chunks:
            counts["errors"] += 1
            continue

        # Embed and store
        texts = [c.text for c in chunks]
        embeddings = embedder.encode(texts)

        store.upsert(chunks, embeddings)

        new_chunk_ids = [c.chunk_id for c in chunks]
        state[path_str] = {
            "mtime": mtime,
            "chunk_ids": new_chunk_ids,
            "indexed_at": time.time(),
            "course": record.course,
            "semester": record.semester,
        }

        if action == "NEW":
            counts["new"] += 1
        else:
            counts["updated"] += 1

    if not dry_run:
        _save_state(state)

    log(
        f"\nDone: {counts['new']} new, {counts['updated']} updated, "
        f"{counts['deleted']} deleted, {counts['skipped']} skipped, "
        f"{counts['errors']} errors"
    )
    return counts


def get_index_stats() -> dict:
    """Return stats about the current index state."""
    state = _load_state()
    if not state:
        return {"total_files": 0, "total_chunks": 0, "courses": {}, "last_run": None}

    total_chunks = sum(len(v.get("chunk_ids", [])) for v in state.values())
    courses = {}
    last_run = None

    for path_str, info in state.items():
        course = info.get("course", "unknown")
        courses[course] = courses.get(course, 0) + 1
        indexed_at = info.get("indexed_at")
        if indexed_at and (last_run is None or indexed_at > last_run):
            last_run = indexed_at

    return {
        "total_files": len(state),
        "total_chunks": total_chunks,
        "courses": courses,
        "last_run": last_run,
    }
