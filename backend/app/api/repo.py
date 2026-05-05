from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import List, Optional
import uuid
import asyncio
from datetime import datetime

from app.ingestion.ingestor import ingest_github_repo, ingest_uploaded_files
from app.config import settings
from app.db.mongo import get_db
from app.embeddings.vector_store import get_vector_store

router = APIRouter()


class GithubRepoRequest(BaseModel):
    url: str
    repo_id: Optional[str] = None


class RepoStatusResponse(BaseModel):
    repo_id: str
    status: str
    chunk_count: int = 0
    source: str = ""
    url: str = ""
    error: str = ""


async def _run_github_ingestion(repo_id: str, url: str):
    """Runs entirely in the background after the HTTP response is sent."""
    db = get_db()
    try:
        await db.repositories.update_one(
            {"repo_id": repo_id},
            {"$set": {
                "repo_id": repo_id,
                "source": "github",
                "url": url,
                "status": "indexing",
                "created_at": datetime.utcnow(),
            }},
            upsert=True,
        )
    except Exception as e:
        print(f"[{repo_id[:8]}] DB mark error: {e}")
    await ingest_github_repo(url, repo_id)


@router.post("/upload-repo")
async def upload_repo(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    repo_id: Optional[str] = None,
):
    repo_id = repo_id or str(uuid.uuid4())
    file_data = []

    for upload in files:
        ext = "." + upload.filename.split(".")[-1].lower() if "." in upload.filename else ""
        if ext not in settings.allowed_ext_list:
            continue
        content_bytes = await upload.read()
        if len(content_bytes) > settings.max_file_size_mb * 1024 * 1024:
            raise HTTPException(400, f"File {upload.filename} exceeds size limit")
        try:
            content = content_bytes.decode("utf-8", errors="replace")
        except Exception:
            continue
        file_data.append({"filename": upload.filename, "content": content})

    if not file_data:
        raise HTTPException(400, "No valid files provided")

    background_tasks.add_task(ingest_uploaded_files, file_data, repo_id)
    return {"repo_id": repo_id, "message": "Indexing started", "files": len(file_data)}


@router.post("/index-code")
async def index_github(body: GithubRepoRequest):
    if not body.url.startswith("https://github.com/"):
        raise HTTPException(400, "Only GitHub URLs are supported")
    repo_id = body.repo_id or str(uuid.uuid4())

    # Fire-and-forget — asyncio.create_task returns before the coroutine runs
    asyncio.create_task(_run_github_ingestion(repo_id, body.url))
    return {"repo_id": repo_id, "message": "GitHub indexing started"}


@router.get("/repo/{repo_id}/status", response_model=RepoStatusResponse)
async def get_repo_status(repo_id: str):
    db = get_db()
    repo = await db.repositories.find_one({"repo_id": repo_id}, {"_id": 0})
    if not repo:
        raise HTTPException(404, "Repository not found")
    return RepoStatusResponse(
        repo_id=repo["repo_id"],
        status=repo.get("status", "unknown"),
        chunk_count=repo.get("chunk_count", 0),
        source=repo.get("source", ""),
        url=repo.get("url", ""),
        error=repo.get("error", ""),
    )


@router.get("/repo/{repo_id}/files")
async def list_repo_files(repo_id: str):
    db = get_db()
    files = await db.chunks.distinct("file_path", {"repo_id": repo_id})
    return {"repo_id": repo_id, "files": sorted(files)}


@router.delete("/repo/{repo_id}")
async def delete_repo(repo_id: str):
    db = get_db()
    await db.chunks.delete_many({"repo_id": repo_id})
    await db.repositories.delete_one({"repo_id": repo_id})
    await db.conversations.delete_many({"repo_id": repo_id})
    get_vector_store().delete_repo(repo_id)
    return {"message": "Repository deleted"}


@router.get("/repositories")
async def list_repositories():
    db = get_db()
    repos = await db.repositories.find({}, {"_id": 0}).to_list(100)
    return {"repositories": repos}
