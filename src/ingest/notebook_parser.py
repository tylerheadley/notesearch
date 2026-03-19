"""Parse Jupyter notebooks via nbformat."""
from pathlib import Path

import nbformat


def parse_notebook(file_path: Path) -> list[str]:
    """Extract cells from a notebook, returning list of text blocks."""
    try:
        nb = nbformat.read(str(file_path), as_version=4)
    except Exception as e:
        print(f"  [WARNING] Could not parse notebook {file_path.name}: {e}")
        return []

    blocks = []
    for i, cell in enumerate(nb.cells):
        cell_type = cell.cell_type
        source = cell.source.strip()
        if not source:
            continue

        if cell_type == "markdown":
            blocks.append(f"[markdown cell {i}]\n{source}")
        elif cell_type == "code":
            block = f"[code cell {i}]\n```\n{source}\n```"
            # Append text outputs
            outputs = getattr(cell, "outputs", [])
            text_outputs = []
            for out in outputs:
                if hasattr(out, "text"):
                    text_outputs.append(out.text)
                elif hasattr(out, "data") and "text/plain" in out.data:
                    text_outputs.append(out.data["text/plain"])
            if text_outputs:
                combined = "\n".join(text_outputs)[:2000]  # cap output length
                block += f"\n[output]\n{combined}"
            blocks.append(block)

    return blocks
