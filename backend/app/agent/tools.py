"""
Agent tools: search_code, summarize_file, explain_function, detect_bugs, suggest_refactor.
"""
from typing import Dict, Any, List
from app.rag.retriever import retrieve, format_context
from app.rag.llm import chat_completion
from app.db.mongo import get_db


async def search_code(query: str, repo_id: str, top_k: int = 5) -> Dict[str, Any]:
    """Search for relevant code chunks."""
    chunks = await retrieve(query, repo_id, top_k)
    return {
        "tool": "search_code",
        "query": query,
        "results": chunks,
        "formatted_context": format_context(chunks),
    }


async def summarize_file(file_path: str, repo_id: str) -> Dict[str, Any]:
    """Summarize a specific file."""
    db = get_db()
    chunks = await db.chunks.find({"repo_id": repo_id, "file_path": file_path}, {"_id": 0}).to_list(100)
    if not chunks:
        return {"tool": "summarize_file", "error": "File not found"}

    content = "\n\n".join([c["content"] for c in chunks])
    prompt = f"Summarize this code file ({file_path}):\n\n```\n{content[:4000]}\n```"
    messages = [
        {"role": "system", "content": "You are a code summarization expert."},
        {"role": "user", "content": prompt},
    ]
    summary = await chat_completion(messages)
    return {"tool": "summarize_file", "file_path": file_path, "summary": summary}


async def explain_function(function_name: str, repo_id: str) -> Dict[str, Any]:
    """Explain a specific function."""
    db = get_db()
    chunk = await db.chunks.find_one({"repo_id": repo_id, "name": function_name}, {"_id": 0})
    if not chunk:
        return {"tool": "explain_function", "error": f"Function '{function_name}' not found"}

    prompt = f"Explain this function:\n\n```{chunk['language']}\n{chunk['content']}\n```"
    messages = [
        {"role": "system", "content": "You are a code explanation expert."},
        {"role": "user", "content": prompt},
    ]
    explanation = await chat_completion(messages)
    return {"tool": "explain_function", "function": function_name, "explanation": explanation, "chunk": chunk}


async def detect_bugs(code_snippet: str, language: str = "python") -> Dict[str, Any]:
    """Detect potential bugs in code."""
    prompt = f"Analyze this {language} code for bugs, security issues, and anti-patterns:\n\n```{language}\n{code_snippet}\n```"
    messages = [
        {"role": "system", "content": "You are a code review expert focused on finding bugs and security issues."},
        {"role": "user", "content": prompt},
    ]
    analysis = await chat_completion(messages)
    return {"tool": "detect_bugs", "analysis": analysis}


async def suggest_refactor(code_snippet: str, language: str = "python") -> Dict[str, Any]:
    """Suggest refactoring improvements."""
    prompt = f"Suggest refactoring improvements for this {language} code:\n\n```{language}\n{code_snippet}\n```"
    messages = [
        {"role": "system", "content": "You are a code refactoring expert."},
        {"role": "user", "content": prompt},
    ]
    suggestions = await chat_completion(messages)
    return {"tool": "suggest_refactor", "suggestions": suggestions}


async def list_files(repo_id: str) -> Dict[str, Any]:
    """List all files in the repository."""
    db = get_db()
    files = await db.chunks.distinct("file_path", {"repo_id": repo_id})
    return {"tool": "list_files", "files": sorted(files)}


async def get_dependencies(file_path: str, repo_id: str) -> Dict[str, Any]:
    """Extract imports/dependencies from a file."""
    db = get_db()
    chunks = await db.chunks.find({"repo_id": repo_id, "file_path": file_path}, {"_id": 0}).to_list(100)
    if not chunks:
        return {"tool": "get_dependencies", "error": "File not found"}

    content = "\n".join([c["content"] for c in chunks])
    # Simple regex-based extraction
    import re
    imports = []
    if chunks[0].get("language") == "python":
        imports = re.findall(r"^(?:from|import)\s+([^\s]+)", content, re.MULTILINE)
    elif chunks[0].get("language") in ("javascript", "typescript"):
        imports = re.findall(r"^import\s+.*?from\s+['\"]([^'\"]+)['\"]", content, re.MULTILINE)

    return {"tool": "get_dependencies", "file_path": file_path, "dependencies": list(set(imports))}
