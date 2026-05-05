from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import hashlib

from app.rag.retriever import retrieve
from app.db.redis_client import cache_get, cache_set

router = APIRouter()


class SearchRequest(BaseModel):
    query: str
    repo_id: str
    top_k: Optional[int] = 5
    language: Optional[str] = None
    chunk_type: Optional[str] = None


@router.post("/search")
async def search_code(body: SearchRequest):
    """Semantic code search."""
    if not body.query.strip():
        raise HTTPException(400, "Query cannot be empty")
    if body.top_k > 20:
        body.top_k = 20

    chunks = await retrieve(body.query, body.repo_id, top_k=body.top_k)

    # Optional post-filter
    if body.language:
        chunks = [c for c in chunks if c.get("language") == body.language]
    if body.chunk_type:
        chunks = [c for c in chunks if c.get("chunk_type") == body.chunk_type]

    return {
        "query": body.query,
        "repo_id": body.repo_id,
        "results": chunks,
        "count": len(chunks),
    }
