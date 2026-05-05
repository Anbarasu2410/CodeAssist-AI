"""
Agentic orchestrator: classifies intent, selects tools, generates grounded answers.
"""
from typing import List, Dict, Any, Optional, AsyncGenerator
from app.agent.intent import classify_intent, extract_entities, route_to_tool, Intent
from app.agent.tools import (
    search_code, summarize_file, explain_function,
    detect_bugs, suggest_refactor, list_files, get_dependencies,
)
from app.rag.retriever import retrieve, format_context
from app.rag.llm import chat_completion, chat_completion_stream, SYSTEM_PROMPT
from app.db.mongo import get_db
from app.db.redis_client import cache_get, cache_set
import hashlib


TOOL_MAP = {
    "search_code": search_code,
    "summarize_file": summarize_file,
    "explain_function": explain_function,
    "detect_bugs": detect_bugs,
    "suggest_refactor": suggest_refactor,
    "list_files": list_files,
    "get_dependencies": get_dependencies,
}


async def run_agent(
    query: str,
    repo_id: str,
    session_id: str,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    Main agent entry point.
    1. Classify intent
    2. Extract entities
    3. Route to tool(s)
    4. Retrieve context
    5. Generate LLM answer
    6. Persist conversation
    """
    # Check cache for identical query
    cache_key = f"agent:{repo_id}:{hashlib.md5(query.encode()).hexdigest()}"
    cached = await cache_get(cache_key)
    if cached and not history:
        return cached

    intent = classify_intent(query)
    entities = extract_entities(query)
    tool_name, tool_args = route_to_tool(intent, entities, query)

    # Execute primary tool
    tool_fn = TOOL_MAP.get(tool_name, search_code)
    tool_args["repo_id"] = repo_id
    if tool_name == "search_code" and "query" not in tool_args:
        tool_args["query"] = query

    tool_result = await tool_fn(**tool_args)

    # Build context for LLM
    context = ""
    if tool_name == "search_code":
        context = tool_result.get("formatted_context", "")
    elif tool_name in ("summarize_file", "explain_function"):
        # Already has LLM answer
        answer = tool_result.get("summary") or tool_result.get("explanation") or tool_result.get("error", "")
        result = {
            "answer": answer,
            "intent": intent,
            "tool_used": tool_name,
            "tool_result": tool_result,
            "chunks": [],
        }
        await _save_conversation(session_id, repo_id, query, answer)
        return result
    elif tool_name == "list_files":
        files = tool_result.get("files", [])
        context = "Files in repository:\n" + "\n".join(files)
    elif tool_name == "get_dependencies":
        deps = tool_result.get("dependencies", [])
        context = f"Dependencies for {tool_args.get('file_path', '')}:\n" + "\n".join(deps)
    else:
        context = str(tool_result)

    # Build message history
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(history[-6:])  # Last 3 turns

    user_message = f"Question: {query}\n\nRelevant code context:\n{context}" if context else query
    messages.append({"role": "user", "content": user_message})

    answer = await chat_completion(messages)

    # Extract chunks for frontend highlighting
    chunks = tool_result.get("results", []) if tool_name == "search_code" else []

    result = {
        "answer": answer,
        "intent": intent,
        "tool_used": tool_name,
        "tool_result": tool_result,
        "chunks": chunks,
    }

    if not history:
        await cache_set(cache_key, result, ttl=300)

    await _save_conversation(session_id, repo_id, query, answer)
    return result


async def _save_conversation(session_id: str, repo_id: str, query: str, answer: str):
    db = get_db()
    from datetime import datetime
    await db.conversations.insert_one({
        "session_id": session_id,
        "repo_id": repo_id,
        "role": "user",
        "content": query,
        "timestamp": datetime.utcnow(),
    })
    await db.conversations.insert_one({
        "session_id": session_id,
        "repo_id": repo_id,
        "role": "assistant",
        "content": answer,
        "timestamp": datetime.utcnow(),
    })


async def get_conversation_history(session_id: str) -> List[Dict[str, str]]:
    db = get_db()
    docs = await db.conversations.find(
        {"session_id": session_id},
        {"_id": 0, "role": 1, "content": 1},
    ).sort("timestamp", 1).to_list(50)
    return [{"role": d["role"], "content": d["content"]} for d in docs]


async def run_agent_stream(
    query: str,
    repo_id: str,
    session_id: str,
    history: Optional[List[Dict[str, str]]] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Streaming variant of run_agent.
    Yields dicts:
      {"type": "meta",  "session_id": ..., "intent": ..., "tool_used": ..., "chunks": [...]}
      {"type": "token", "content": "..."}
      {"type": "done"}
    """
    intent = classify_intent(query)
    entities = extract_entities(query)
    tool_name, tool_args = route_to_tool(intent, entities, query)

    tool_fn = TOOL_MAP.get(tool_name, search_code)
    tool_args["repo_id"] = repo_id
    if tool_name == "search_code" and "query" not in tool_args:
        tool_args["query"] = query

    tool_result = await tool_fn(**tool_args)

    # For tools that already produce a full answer, stream it character-by-character
    if tool_name in ("summarize_file", "explain_function"):
        answer = tool_result.get("summary") or tool_result.get("explanation") or tool_result.get("error", "")
        yield {"type": "meta", "session_id": session_id, "intent": intent, "tool_used": tool_name, "chunks": []}
        yield {"type": "token", "content": answer}
        yield {"type": "done"}
        await _save_conversation(session_id, repo_id, query, answer)
        return

    # Build context
    if tool_name == "search_code":
        context = tool_result.get("formatted_context", "")
    elif tool_name == "list_files":
        files = tool_result.get("files", [])
        context = "Files in repository:\n" + "\n".join(files)
    elif tool_name == "get_dependencies":
        deps = tool_result.get("dependencies", [])
        context = f"Dependencies for {tool_args.get('file_path', '')}:\n" + "\n".join(deps)
    else:
        context = str(tool_result)

    chunks = tool_result.get("results", []) if tool_name == "search_code" else []

    # Emit metadata first so the frontend can set session_id / show chunks immediately
    yield {"type": "meta", "session_id": session_id, "intent": intent, "tool_used": tool_name, "chunks": chunks}

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(history[-6:])
    user_message = f"Question: {query}\n\nRelevant code context:\n{context}" if context else query
    messages.append({"role": "user", "content": user_message})

    full_answer = []
    try:
        async for token in chat_completion_stream(messages):
            full_answer.append(token)
            yield {"type": "token", "content": token}
    except Exception as e:
        err_msg = str(e)
        if "insufficient_quota" in err_msg or "429" in err_msg:
            yield {"type": "error", "content": "OpenAI quota exceeded. Please add credits at platform.openai.com or switch to a different LLM provider."}
        elif "401" in err_msg or "invalid_api_key" in err_msg:
            yield {"type": "error", "content": "Invalid OpenAI API key. Check OPENAI_API_KEY in backend/.env."}
        else:
            yield {"type": "error", "content": f"LLM error: {err_msg[:200]}"}
        return

    yield {"type": "done"}
    await _save_conversation(session_id, repo_id, query, "".join(full_answer))
