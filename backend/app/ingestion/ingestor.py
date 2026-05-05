"""
Orchestrates ingestion: load → parse → embed → store.
"""
import uuid
from datetime import datetime
from typing import List, Dict, Any

from app.ingestion.parser import parse_file, CodeChunk
from app.ingestion.github_loader import load_github_repo, load_local_files
from app.embeddings.embedder import get_embedder
from app.embeddings.vector_store import get_vector_store
from app.db.mongo import get_db


async def ingest_github_repo(repo_url: str, repo_id: str = None) -> Dict[str, Any]:
    repo_id = repo_id or str(uuid.uuid4())
    db = get_db()

    # Status already set to "indexing" by the endpoint — just proceed
    chunks = []
    try:
        async for file_path, content in load_github_repo(repo_url):
            file_chunks = parse_file(content, file_path)
            chunks.extend(file_chunks)
    except RuntimeError as e:
        await db.repositories.update_one(
            {"repo_id": repo_id},
            {"$set": {"status": "error", "error": str(e), "chunk_count": 0}},
            upsert=True,
        )
        print(f"[{repo_id[:8]}] Error: {e}")
        return {"repo_id": repo_id, "chunks_indexed": 0, "error": str(e)}

    return await _index_chunks(chunks, repo_id, db)


async def ingest_uploaded_files(files: List[Dict[str, str]], repo_id: str = None) -> Dict[str, Any]:
    """files: list of {filename, content}"""
    repo_id = repo_id or str(uuid.uuid4())
    db = get_db()

    await db.repositories.update_one(
        {"repo_id": repo_id},
        {"$set": {
            "repo_id": repo_id,
            "source": "upload",
            "status": "indexing",
            "created_at": datetime.utcnow(),
        }},
        upsert=True,
    )

    chunks = []
    for f in files:
        file_chunks = parse_file(f["content"], f["filename"])
        chunks.extend(file_chunks)

    return await _index_chunks(chunks, repo_id, db)


async def _index_chunks(chunks: List[CodeChunk], repo_id: str, db) -> Dict[str, Any]:
    if not chunks:
        await db.repositories.update_one(
            {"repo_id": repo_id},
            {"$set": {"status": "empty", "chunk_count": 0}},
        )
        return {"repo_id": repo_id, "chunks_indexed": 0}

    print(f"[{repo_id[:8]}] Embedding {len(chunks)} chunks...")
    embedder = get_embedder()
    vector_store = get_vector_store()

    texts = [c.content for c in chunks]

    # Run embedding in a thread so it doesn't block the event loop
    import asyncio
    loop = asyncio.get_event_loop()
    embeddings = await loop.run_in_executor(None, embedder.embed_batch, texts)

    chunk_docs = []
    ids = []
    metadatas = []

    for chunk, embedding in zip(chunks, embeddings):
        chunk_id = str(uuid.uuid4())
        doc = {
            "chunk_id": chunk_id,
            "repo_id": repo_id,
            "content": chunk.content,
            "file_path": chunk.file_path,
            "language": chunk.language,
            "chunk_type": chunk.chunk_type,
            "name": chunk.name,
            "start_line": chunk.start_line,
            "end_line": chunk.end_line,
            "metadata": chunk.metadata,
        }
        chunk_docs.append(doc)
        ids.append(chunk_id)
        metadatas.append({
            "chunk_id": chunk_id,
            "repo_id": repo_id,
            "file_path": chunk.file_path,
            "language": chunk.language,
            "chunk_type": chunk.chunk_type,
            "name": chunk.name or "",
        })

    # Store in MongoDB
    await db.chunks.delete_many({"repo_id": repo_id})
    await db.chunks.insert_many(chunk_docs)

    # Store in vector store (also run in executor to avoid blocking)
    await loop.run_in_executor(
        None,
        lambda: vector_store.add(ids=ids, embeddings=embeddings, texts=texts, metadatas=metadatas, repo_id=repo_id)
    )

    await db.repositories.update_one(
        {"repo_id": repo_id},
        {"$set": {"status": "ready", "chunk_count": len(chunks)}},
    )

    print(f"[{repo_id[:8]}] Done — {len(chunks)} chunks indexed")
    return {"repo_id": repo_id, "chunks_indexed": len(chunks)}
