"""Parse .docx files via python-docx."""
from pathlib import Path


def parse_docx(file_path: Path) -> str:
    """Extract paragraph text from a .docx file."""
    try:
        from docx import Document
        doc = Document(str(file_path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paragraphs)
    except Exception as e:
        print(f"  [WARNING] Could not parse docx {file_path.name}: {e}")
        return ""
