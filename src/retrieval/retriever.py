"""Embed query → search ChromaDB → deduplicate → return ranked chunks."""
from typing import Optional

from src.config import TOP_K_RESULTS, MAX_CHUNKS_PER_FILE
from src.embeddings.embedder import Embedder
from src.store.vector_store import VectorStore


class Retriever:
    def __init__(self):
        self.embedder = Embedder()
        self.store = VectorStore()

    def retrieve(
        self,
        query: str,
        n_results: int = TOP_K_RESULTS,
        course_filter: Optional[str] = None,
        semester_filter: Optional[str] = None,
    ) -> list[dict]:
        """
        Retrieve relevant chunks for a query.

        Args:
            query: natural language question
            n_results: number of results to return
            course_filter: restrict to a specific course code (e.g. "MATH157")
            semester_filter: restrict to a semester (e.g. "Semester1")

        Returns:
            List of chunk dicts with id, text, metadata, distance
        """
        # Build optional where filter
        where = None
        filters = []
        if course_filter and course_filter.strip():
            filters.append({"course": {"$eq": course_filter.strip()}})
        if semester_filter and semester_filter.strip() and semester_filter != "All":
            filters.append({"semester": {"$eq": semester_filter.strip()}})

        if len(filters) == 1:
            where = filters[0]
        elif len(filters) > 1:
            where = {"$and": filters}

        embedding = self.embedder.encode_single(query)

        # Fetch more than needed so we can deduplicate
        raw_results = self.store.query(
            embedding=embedding,
            n_results=n_results * 3,
            where=where,
        )

        # Deduplicate: max MAX_CHUNKS_PER_FILE chunks per source file
        seen_files: dict[str, int] = {}
        deduplicated = []
        for result in raw_results:
            file_path = result["metadata"].get("file_path", "")
            count = seen_files.get(file_path, 0)
            if count < MAX_CHUNKS_PER_FILE:
                deduplicated.append(result)
                seen_files[file_path] = count + 1
            if len(deduplicated) >= n_results:
                break

        return deduplicated
