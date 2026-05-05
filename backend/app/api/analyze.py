from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List

from app.analysis.static_analyzer import analyze_file
from app.ingestion.parser import detect_language
from app.db.mongo import get_db
from app.agent.tools import detect_bugs, suggest_refactor, get_dependencies

router = APIRouter()


class AnalyzeRequest(BaseModel):
    repo_id: str
    file_path: Optional[str] = None
    code: Optional[str] = None
    language: Optional[str] = None


@router.post("/analyze")
async def analyze(body: AnalyzeRequest):
    """Static analysis on a file or code snippet."""
    if body.code:
        lang = body.language or "python"
        result = analyze_file(body.code, "snippet", lang)
        return result

    if body.file_path:
        db = get_db()
        chunks = await db.chunks.find(
            {"repo_id": body.repo_id, "file_path": body.file_path},
            {"_id": 0}
        ).to_list(100)
        if not chunks:
            raise HTTPException(404, "File not found in repository")
        content = "\n\n".join([c["content"] for c in chunks])
        lang = chunks[0].get("language", "python")
        return analyze_file(content, body.file_path, lang)

    raise HTTPException(400, "Provide either file_path or code")


@router.post("/analyze/bugs")
async def analyze_bugs(body: AnalyzeRequest):
    """AI-powered bug detection."""
    if not body.code and not body.file_path:
        raise HTTPException(400, "Provide code or file_path")

    code = body.code
    language = body.language or "python"

    if body.file_path and not code:
        db = get_db()
        chunks = await db.chunks.find(
            {"repo_id": body.repo_id, "file_path": body.file_path},
            {"_id": 0}
        ).to_list(50)
        if not chunks:
            raise HTTPException(404, "File not found")
        code = "\n\n".join([c["content"] for c in chunks[:10]])
        language = chunks[0].get("language", "python")

    return await detect_bugs(code, language)


@router.post("/analyze/refactor")
async def analyze_refactor(body: AnalyzeRequest):
    """AI-powered refactoring suggestions."""
    if not body.code:
        raise HTTPException(400, "Provide code snippet")
    return await suggest_refactor(body.code, body.language or "python")


@router.get("/analyze/{repo_id}/dependencies")
async def repo_dependencies(repo_id: str, file_path: Optional[str] = None):
    """Get dependency map for a file or whole repo."""
    db = get_db()
    if file_path:
        return await get_dependencies(file_path, repo_id)

    # All files
    files = await db.chunks.distinct("file_path", {"repo_id": repo_id})
    dep_map = {}
    for fp in files[:20]:  # Limit to avoid timeout
        result = await get_dependencies(fp, repo_id)
        dep_map[fp] = result.get("dependencies", [])
    return {"repo_id": repo_id, "dependency_map": dep_map}


@router.get("/analyze/{repo_id}/summary")
async def repo_summary(repo_id: str):
    """High-level repository summary."""
    db = get_db()
    repo = await db.repositories.find_one({"repo_id": repo_id}, {"_id": 0})
    if not repo:
        raise HTTPException(404, "Repository not found")

    files = await db.chunks.distinct("file_path", {"repo_id": repo_id})
    lang_counts = {}
    type_counts = {}

    pipeline = [
        {"$match": {"repo_id": repo_id}},
        {"$group": {"_id": "$language", "count": {"$sum": 1}}},
    ]
    async for doc in db.chunks.aggregate(pipeline):
        lang_counts[doc["_id"]] = doc["count"]

    pipeline2 = [
        {"$match": {"repo_id": repo_id}},
        {"$group": {"_id": "$chunk_type", "count": {"$sum": 1}}},
    ]
    async for doc in db.chunks.aggregate(pipeline2):
        type_counts[doc["_id"]] = doc["count"]

    return {
        "repo_id": repo_id,
        "status": repo.get("status"),
        "total_files": len(files),
        "total_chunks": repo.get("chunk_count", 0),
        "languages": lang_counts,
        "chunk_types": type_counts,
        "files": files[:50],
    }
