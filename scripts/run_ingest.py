#!/usr/bin/env python3
"""CLI script to run the ingestion pipeline.

Usage:
    python scripts/run_ingest.py
    python scripts/run_ingest.py --force
    python scripts/run_ingest.py --dry-run
"""
import argparse
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from src.ingest.pipeline import run


def main():
    parser = argparse.ArgumentParser(description="Ingest notes into the vector store")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Scan and report without actually indexing",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-index all files regardless of modification time",
    )
    args = parser.parse_args()

    if args.dry_run:
        print("=== DRY RUN — no files will be indexed ===\n")
    if args.force:
        print("=== FORCE mode — all files will be re-indexed ===\n")

    counts = run(dry_run=args.dry_run, force=args.force)

    print(f"\nSummary:")
    print(f"  New:     {counts['new']}")
    print(f"  Updated: {counts['updated']}")
    print(f"  Deleted: {counts['deleted']}")
    print(f"  Skipped: {counts['skipped']}")
    print(f"  Errors:  {counts['errors']}")


if __name__ == "__main__":
    main()
