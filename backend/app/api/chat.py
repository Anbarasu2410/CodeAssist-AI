from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, List
import uuid
import json

from app.agent.agent import run_agent, run_agent_stream, get_conversation_history
from app.db.mongo import get_db

router = APIRouter()


class ChatRequest(BaseModel):
    query: str
    repo_id: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    session_id: str
    intent: str
    tool_used: str
    chunks: List[dict] = []


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest):
    """Main chat endpoint with RAG + agent."""
    if not body.query.strip():
        raise HTTPException(400, "Query cannot be empty")

    db = get_db()
    repo = await db.repositories.find_one({"repo_id": body.repo_id})
    if not repo:
        raise HTTPException(404, "Repository not found. Please index a repository first.")
    if repo.get("status") != "ready":
        raise HTTPException(400, f"Repository is not ready yet. Status: {repo.get('status')}")

    session_id = body.session_id or str(uuid.uuid4())
    history = await get_conversation_history(session_id) if body.session_id else []

    result = await run_agent(
        query=body.query,
        repo_id=body.repo_id,
        session_id=session_id,
        history=history,
    )

    return ChatResponse(
        answer=result["answer"],
        session_id=session_id,
        intent=result["intent"],
        tool_used=result["tool_used"],
        chunks=result.get("chunks", []),
    )


@router.post("/chat/stream")
async def chat_stream(body: ChatRequest):
    """Streaming chat endpoint — returns SSE tokens as they arrive."""
    if not body.query.strip():
        raise HTTPException(400, "Query cannot be empty")

    db = get_db()
    repo = await db.repositories.find_one({"repo_id": body.repo_id})
    if not repo:
        raise HTTPException(404, "Repository not found. Please index a repository first.")
    if repo.get("status") != "ready":
        raise HTTPException(400, f"Repository is not ready yet. Status: {repo.get('status')}")

    session_id = body.session_id or str(uuid.uuid4())
    history = await get_conversation_history(session_id) if body.session_id else []

    async def event_stream():
        try:
            async for event in run_agent_stream(
                query=body.query,
                repo_id=body.repo_id,
                session_id=session_id,
                history=history,
            ):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': _friendly_error(e)})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/chat/{session_id}/history")
async def get_history(session_id: str):
    history = await get_conversation_history(session_id)
    return {"session_id": session_id, "history": history}


@router.delete("/chat/{session_id}")
async def clear_session(session_id: str):
    db = get_db()
    await db.conversations.delete_many({"session_id": session_id})
    return {"message": "Session cleared"}


def _friendly_error(e: Exception) -> str:
    msg = str(e)
    if "insufficient_quota" in msg or "429" in msg:
        return "OpenAI quota exceeded. Please add credits at platform.openai.com or switch LLM_PROVIDER to a free alternative."
    if "401" in msg or "invalid_api_key" in msg:
        return "Invalid OpenAI API key. Check OPENAI_API_KEY in backend/.env."
    if "rate_limit" in msg.lower():
        return "OpenAI rate limit hit. Please wait a moment and try again."
    return f"LLM error: {msg[:200]}"
