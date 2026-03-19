"""Sentence-transformers embedding wrapper with MPS support."""
from typing import Union

import numpy as np

from src.config import EMBEDDING_MODEL, EMBEDDING_BATCH_SIZE


class Embedder:
    def __init__(self, model_name: str = EMBEDDING_MODEL):
        from sentence_transformers import SentenceTransformer
        import torch

        self.model = SentenceTransformer(model_name)

        # Auto-detect best device
        if torch.backends.mps.is_available():
            device = "mps"
        elif torch.cuda.is_available():
            device = "cuda"
        else:
            device = "cpu"

        self.model = self.model.to(device)
        self.device = device

    def encode(self, texts: list[str]) -> list[list[float]]:
        """Encode a list of strings into embedding vectors."""
        if not texts:
            return []
        embeddings = self.model.encode(
            texts,
            batch_size=EMBEDDING_BATCH_SIZE,
            show_progress_bar=len(texts) > 50,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return embeddings.tolist()

    def encode_single(self, text: str) -> list[float]:
        return self.encode([text])[0]
