#!/usr/bin/env python3
"""Inspect the current index — chunk counts per course, file type breakdown.

Usage:
    python scripts/check_index.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from src.ingest.pipeline import get_index_stats
from src.store.vector_store import VectorStore


def main():
    stats = get_index_stats()

    print("=== NoteSearch Index Status ===\n")
    print(f"Total files indexed : {stats['total_files']}")
    print(f"Total chunks        : {stats['total_chunks']}")

    if stats.get("last_run"):
        from datetime import datetime
        last = datetime.fromtimestamp(stats["last_run"]).strftime("%Y-%m-%d %H:%M:%S")
        print(f"Last run            : {last}")

    if stats["courses"]:
        print("\nFiles per course:")
        for course, count in sorted(stats["courses"].items()):
            print(f"  {course:<20} {count} files")

    print("\nChunks per course (from ChromaDB):")
    try:
        store = VectorStore()
        course_chunks = store.get_course_counts()
        for course, count in sorted(course_chunks.items()):
            print(f"  {course:<20} {count} chunks")
        print(f"\nTotal chunks in DB  : {store.count()}")
    except Exception as e:
        print(f"  (Could not query ChromaDB: {e})")


if __name__ == "__main__":
    main()
