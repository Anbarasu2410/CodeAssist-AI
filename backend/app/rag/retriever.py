"""
RAG retriever: embed query → search vector store → fetch full chunk metadata from MongoDB.
"""
from typing import List, Dict, Any
from app.embeddings.embedder import get_embedder
from app.embeddings.vector_store import get_vector_store
from app.db.mongo import get_db
from app.db.redis_client import cache_get, cache_set
import hashlib
import json


async def retrieve(query: str, repo_id: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """Return top-k relevant code chunks for a query."""
    cache_key = f"retrieve:{repo_id}:{hashlib.md5(query.encode()).hexdigest()}:{top_k}"
    cached = await cache_get(cache_key)
    if cached:
        return cached

    embedder = get_embedder()
    vector_store = get_vector_store()

    query_embedding = embedder.embed(query)
    raw_results = vector_store.search(query_embedding, repo_id, top_k=top_k)

    # Enrich with full MongoDB metadata
    db = get_db()
    enriched = []
    for r in raw_results:
        chunk_id = r["metadata"].get("chunk_id")
        if chunk_id:
            doc = await db.chunks.find_one({"chunk_id": chunk_id}, {"_id": 0})
            if doc:
                doc["score"] = r["score"]
                enriched.append(doc)
            else:
                enriched.append({**r["metadata"], "content": r["content"], "score": r["score"]})
        else:
            enriched.append({**r["metadata"], "content": r["content"], "score": r["score"]})

    await cache_set(cache_key, enriched, ttl=600)
    return enriched


def format_context(chunks: List[Dict[str, Any]]) -> str:
    """Format retrieved chunks into a context string for the LLM."""
    parts = []
    for i, chunk in enumerate(chunks, 1):
        header = f"[{i}] File: {chunk.get('file_path', 'unknown')}"
        if chunk.get("name"):
            header += f" | {chunk.get('chunk_type', 'block')}: {chunk['name']}"
        header += f" | Lines {chunk.get('start_line', '?')}-{chunk.get('end_line', '?')}"
        parts.append(f"{header}\n```{chunk.get('language', '')}\n{chunk['content']}\n```")
    return "\n\n".join(parts)
