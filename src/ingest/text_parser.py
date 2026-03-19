"""Parse plain text and markdown files."""
from pathlib import Path


def parse_text(file_path: Path) -> str:
    """Read a text/markdown file with encoding fallback."""
    try:
        return file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return file_path.read_text(encoding="latin-1")
