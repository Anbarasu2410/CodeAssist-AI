"""
Sentence Transformer embedder with singleton pattern.
"""
from typing import List
import numpy as np
from sentence_transformers import SentenceTransformer
from app.config import settings

_embedder_instance = None


class CodeEmbedder:
    def __init__(self, model_name: str):
        print(f"Loading embedding model: {model_name}")
        self.model = SentenceTransformer(model_name)
        self.dimension = self.model.get_sentence_embedding_dimension()

    def embed(self, text: str) -> List[float]:
        vec = self.model.encode(text, normalize_embeddings=True)
        return vec.tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        vecs = self.model.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False)
        return vecs.tolist()


def get_embedder() -> CodeEmbedder:
    global _embedder_instance
    if _embedder_instance is None:
        _embedder_instance = CodeEmbedder(settings.embedding_model)
    return _embedder_instance
