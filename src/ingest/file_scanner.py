"""Walk notes/ directory and emit FileRecord objects."""
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from src.config import (
    NOTES_DIR, PRUNE_DIRS, PRUNE_PATH_FRAGMENTS,
    SKIP_EXTENSIONS, CREDENTIAL_PATTERNS, CREDENTIAL_EXTENSIONS,
    SUPPORTED_EXTENSIONS,
)


@dataclass
class FileRecord:
    path: Path
    course: str
    semester: str
    source_type: str  # "class" or "project"
    ext: str


# Pre-compile credential pattern regexes.
# Use prefix boundary only (not suffix) to catch plurals/suffixes like "passwords", "tokens".
_CREDENTIAL_REGEXES = [
    re.compile(r"\b" + re.escape(p.lower()))
    for p in CREDENTIAL_PATTERNS
]


def _is_credential_file(path: Path) -> bool:
    if path.suffix.lower() in CREDENTIAL_EXTENSIONS:
        return True
    # Normalize stem: split on separators and camelCase boundaries for word matching
    stem = path.stem
    # Insert space before sequences of uppercase letters (handles camelCase and ALL_CAPS)
    stem = re.sub(r"([a-z])([A-Z])", r"\1 \2", stem)
    stem = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", stem)
    name_normalized = re.sub(r"[_\-.]", " ", stem.lower())
    return any(rx.search(name_normalized) for rx in _CREDENTIAL_REGEXES)


def _extract_metadata(path: Path) -> tuple[str, str, str]:
    """Extract (semester, course, source_type) from path structure."""
    parts = path.parts

    # Look for "classes/SemesterN/COURSE" pattern
    for i, part in enumerate(parts):
        if part == "classes" and i + 2 < len(parts):
            semester = parts[i + 1]  # e.g. "Semester1"
            course = parts[i + 2]    # e.g. "MATH157"
            return semester, course, "class"

    # Look for "projects/PROJECT_NAME" pattern
    for i, part in enumerate(parts):
        if part == "projects" and i + 1 < len(parts):
            project = parts[i + 1]
            return "project", project, "project"

    return "unknown", "unknown", "unknown"


def scan_notes(notes_dir: Path = NOTES_DIR) -> Iterator[FileRecord]:
    """Walk notes_dir and yield FileRecord for each supported file."""
    for root, dirs, files in os.walk(notes_dir, topdown=True):
        root_path = Path(root)

        # Prune unwanted directories in-place (modifies dirs to prevent descent)
        dirs[:] = [
            d for d in dirs
            if d not in PRUNE_DIRS
            and not any(frag in str(root_path / d) for frag in PRUNE_PATH_FRAGMENTS)
        ]

        # Check if this path itself is under a pruned fragment
        root_str = str(root_path)
        if any(frag in root_str for frag in PRUNE_PATH_FRAGMENTS):
            continue

        for filename in files:
            file_path = root_path / filename
            ext = file_path.suffix.lower()

            # Skip hidden files
            if filename.startswith("."):
                continue

            # Credential check — warn and skip
            if _is_credential_file(file_path):
                print(f"  [WARNING] Credential-like file skipped: {file_path}")
                continue

            # Skip by extension
            if ext in SKIP_EXTENSIONS:
                continue

            # Only process supported extensions
            if ext not in SUPPORTED_EXTENSIONS:
                continue

            semester, course, source_type = _extract_metadata(file_path)
            yield FileRecord(
                path=file_path,
                course=course,
                semester=semester,
                source_type=source_type,
                ext=ext,
            )
