"""
Unified vector store interface supporting ChromaDB and FAISS.
"""
from typing import List, Dict, Any, Optional
from app.config import settings

_store_instance = None


class ChromaVectorStore:
    def __init__(self, persist_dir: str):
        import chromadb
        import os
        os.environ["ANONYMIZED_TELEMETRY"] = "False"  # suppress telemetry errors
        self.client = chromadb.PersistentClient(path=persist_dir)

    def _collection(self, repo_id: str):
        name = f"repo_{repo_id.replace('-', '_')}"
        return self.client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})

    def add(self, ids: List[str], embeddings: List[List[float]], texts: List[str],
            metadatas: List[Dict], repo_id: str):
        col = self._collection(repo_id)
        # Chroma has a 5461 batch limit
        batch = 500
        for i in range(0, len(ids), batch):
            col.add(
                ids=ids[i:i+batch],
                embeddings=embeddings[i:i+batch],
                documents=texts[i:i+batch],
                metadatas=metadatas[i:i+batch],
            )

    def search(self, query_embedding: List[float], repo_id: str, top_k: int = 5) -> List[Dict]:
        col = self._collection(repo_id)
        results = col.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, col.count()),
            include=["documents", "metadatas", "distances"],
        )
        output = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            output.append({"content": doc, "metadata": meta, "score": 1 - dist})
        return output

    def delete_repo(self, repo_id: str):
        name = f"repo_{repo_id.replace('-', '_')}"
        try:
            self.client.delete_collection(name)
        except Exception:
            pass


class FAISSVectorStore:
    def __init__(self, index_dir: str):
        import faiss
        import os
        self.faiss = faiss
        self.index_dir = index_dir
        os.makedirs(index_dir, exist_ok=True)
        self._indexes: Dict[str, Any] = {}
        self._metadata: Dict[str, List[Dict]] = {}

    def _get_index(self, repo_id: str, dim: int = 384):
        if repo_id not in self._indexes:
            index = self.faiss.IndexFlatIP(dim)  # Inner product (cosine with normalized vecs)
            self._indexes[repo_id] = index
            self._metadata[repo_id] = []
        return self._indexes[repo_id]

    def add(self, ids: List[str], embeddings: List[List[float]], texts: List[str],
            metadatas: List[Dict], repo_id: str):
        import numpy as np
        vecs = np.array(embeddings, dtype="float32")
        dim = vecs.shape[1]
        index = self._get_index(repo_id, dim)
        # Reset for re-indexing
        self._indexes[repo_id] = self.faiss.IndexFlatIP(dim)
        self._metadata[repo_id] = []
        index = self._indexes[repo_id]
        index.add(vecs)
        for i, (chunk_id, text, meta) in enumerate(zip(ids, texts, metadatas)):
            self._metadata[repo_id].append({"content": text, "metadata": meta, "faiss_idx": i})

    def search(self, query_embedding: List[float], repo_id: str, top_k: int = 5) -> List[Dict]:
        import numpy as np
        if repo_id not in self._indexes:
            return []
        index = self._indexes[repo_id]
        vec = np.array([query_embedding], dtype="float32")
        scores, indices = index.search(vec, min(top_k, index.ntotal))
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            item = self._metadata[repo_id][idx]
            results.append({"content": item["content"], "metadata": item["metadata"], "score": float(score)})
        return results

    def delete_repo(self, repo_id: str):
        self._indexes.pop(repo_id, None)
        self._metadata.pop(repo_id, None)


def get_vector_store():
    global _store_instance
    if _store_instance is None:
        if settings.vector_store == "faiss":
            _store_instance = FAISSVectorStore(settings.faiss_index_dir)
        else:
            _store_instance = ChromaVectorStore(settings.chroma_persist_dir)
    return _store_instance
