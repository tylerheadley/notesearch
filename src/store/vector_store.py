"""ChromaDB wrapper for upsert, query, and delete operations."""
from pathlib import Path
from typing import Optional

import chromadb
from chromadb.config import Settings

from src.config import CHROMA_DIR, CHROMA_COLLECTION, TOP_K_RESULTS, MAX_CHUNKS_PER_FILE
from src.ingest.chunker import Chunk


class VectorStore:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.collection = self.client.get_or_create_collection(
            name=CHROMA_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )

    UPSERT_BATCH_SIZE = 500

    def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        """Upsert chunks with their embeddings into the collection."""
        if not chunks:
            return

        ids = [c.chunk_id for c in chunks]
        documents = [c.text for c in chunks]
        metadatas = [
            {
                "file_path": c.file_path,
                "course": c.course,
                "semester": c.semester,
                "source_type": c.source_type,
                "ext": c.ext,
                "page_number": c.page_number,
                "is_ocr": c.is_ocr,
                "chunk_index": c.chunk_index,
            }
            for c in chunks
        ]

        # Batch to respect ChromaDB's max batch size
        for start in range(0, len(ids), self.UPSERT_BATCH_SIZE):
            end = start + self.UPSERT_BATCH_SIZE
            self.collection.upsert(
                ids=ids[start:end],
                embeddings=embeddings[start:end],
                documents=documents[start:end],
                metadatas=metadatas[start:end],
            )

    def query(
        self,
        embedding: list[float],
        n_results: int = TOP_K_RESULTS,
        where: Optional[dict] = None,
    ) -> list[dict]:
        """
        Query for similar chunks.

        Returns list of dicts with keys:
            id, text, metadata, distance
        """
        kwargs = {
            "query_embeddings": [embedding],
            "n_results": min(n_results, max(1, self.collection.count())),
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where

        results = self.collection.query(**kwargs)

        if not results["ids"] or not results["ids"][0]:
            return []

        output = []
        for i, chunk_id in enumerate(results["ids"][0]):
            output.append({
                "id": chunk_id,
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i],
            })
        return output

    def delete_chunks(self, chunk_ids: list[str]) -> None:
        """Delete chunks by ID."""
        if not chunk_ids:
            return
        try:
            self.collection.delete(ids=chunk_ids)
        except Exception as e:
            print(f"  [WARNING] Error deleting chunks: {e}")

    def get_all_chunk_ids(self) -> set[str]:
        """Return all chunk IDs currently in the collection."""
        results = self.collection.get(include=[])
        return set(results["ids"])

    def count(self) -> int:
        return self.collection.count()

    def get_course_counts(self) -> dict[str, int]:
        """Return chunk count per course, paginating to avoid SQLite variable limits."""
        counts: dict[str, int] = {}
        batch_size = 1000
        offset = 0
        total = self.collection.count()

        while offset < total:
            results = self.collection.get(
                include=["metadatas"],
                limit=batch_size,
                offset=offset,
            )
            for meta in results["metadatas"]:
                course = meta.get("course", "unknown")
                counts[course] = counts.get(course, 0) + 1
            offset += batch_size

        return counts
