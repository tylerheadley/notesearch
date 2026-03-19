"""Parse code files: .py, .java, .R, .Rmd, .sql, .pl, .c, .cpp, .h, .sh."""
import re
from pathlib import Path


def _strip_rmd_frontmatter(text: str) -> str:
    """Strip YAML frontmatter from .Rmd files."""
    if text.startswith("---"):
        end = text.find("---", 3)
        if end != -1:
            text = text[end + 3:].lstrip()
    return text


def parse_code(file_path: Path) -> str:
    """Read a code file and return its text content."""
    try:
        text = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = file_path.read_text(encoding="latin-1")

    if file_path.suffix.lower() == ".rmd":
        text = _strip_rmd_frontmatter(text)

    # Prepend filename for context
    return f"[File: {file_path.name}]\n{text}"
