"""Build prompt and call Anthropic Claude with streaming."""
from pathlib import Path
from typing import Iterator

import anthropic

from src.config import ANTHROPIC_API_KEY, CLAUDE_MODEL


SYSTEM_PROMPT = """You are a study assistant for college coursework notes. \
Answer using only the provided context. Always cite which course and document \
your answer comes from. If the context is insufficient, say so clearly."""


def _format_context(chunks: list[dict]) -> str:
    blocks = []
    for i, chunk in enumerate(chunks, 1):
        meta = chunk["metadata"]
        course = meta.get("course", "unknown")
        file_path = meta.get("file_path", "")
        filename = Path(file_path).name if file_path else "unknown"
        page = meta.get("page_number", 0)

        header = f"[Context Block {i} — course: {course}, file: {filename}"
        if page:
            header += f", page: {page}"
        header += "]"

        blocks.append(f"{header}\n{chunk['text']}")

    return "\n\n".join(blocks)


def stream_response(
    query: str,
    chunks: list[dict],
    api_key: str = ANTHROPIC_API_KEY,
) -> Iterator[str]:
    """
    Build prompt from retrieved chunks and stream Claude's response.

    Yields text delta strings as they arrive.
    """
    if not api_key:
        yield "[Error: ANTHROPIC_API_KEY not set. Please add it to your .env file.]"
        return

    client = anthropic.Anthropic(api_key=api_key)
    context = _format_context(chunks)

    user_message = f"{context}\n\nUser question: {query}"

    try:
        with client.messages.stream(
            model=CLAUDE_MODEL,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        ) as stream:
            for text in stream.text_stream:
                yield text
    except anthropic.APIError as e:
        yield f"\n[API Error: {e}]"
    except Exception as e:
        yield f"\n[Error: {e}]"


def get_response(
    query: str,
    chunks: list[dict],
    api_key: str = ANTHROPIC_API_KEY,
) -> str:
    """Non-streaming version for testing."""
    return "".join(stream_response(query, chunks, api_key))
