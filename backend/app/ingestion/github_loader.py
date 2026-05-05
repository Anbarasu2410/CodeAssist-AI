"""
Fast GitHub loader using the Git Trees API (1 call for full tree)
then concurrent file fetching.
"""
import asyncio
import base64
from pathlib import Path
from typing import AsyncGenerator, Tuple, List, Dict
import httpx

from app.config import settings


async def load_github_repo(repo_url: str) -> AsyncGenerator[Tuple[str, str], None]:
    parts = repo_url.rstrip("/").split("/")
    owner, repo = parts[-2], parts[-1].replace(".git", "")

    headers = {"Accept": "application/vnd.github.v3+json", "User-Agent": "CodeAssistant"}
    token = settings.github_token
    if token and token != "your_github_token_here":
        headers["Authorization"] = f"token {token}"

    async with httpx.AsyncClient(headers=headers, timeout=30) as client:
        # Step 1: get default branch
        repo_resp = await client.get(f"https://api.github.com/repos/{owner}/{repo}")
        _check_response(repo_resp, owner, repo)
        default_branch = repo_resp.json().get("default_branch", "main")

        # Step 2: get full tree in ONE request (recursive)
        tree_resp = await client.get(
            f"https://api.github.com/repos/{owner}/{repo}/git/trees/{default_branch}",
            params={"recursive": "1"},
        )
        _check_response(tree_resp, owner, repo)
        tree_data = tree_resp.json()

        if tree_data.get("truncated"):
            # Very large repo — fall back to contents API but still concurrent
            pass

        # Filter to allowed files only
        skip_dirs = {"node_modules", ".git", "__pycache__", "dist", "build", ".next", "venv", ".venv"}
        files_to_fetch: List[Dict] = []
        for item in tree_data.get("tree", []):
            if item["type"] != "blob":
                continue
            path = item["path"]
            # Skip blacklisted dirs
            parts_path = path.split("/")
            if any(p in skip_dirs for p in parts_path[:-1]):
                continue
            ext = Path(path).suffix.lower()
            if ext not in settings.allowed_ext_list:
                continue
            if item.get("size", 0) > settings.max_file_size_mb * 1024 * 1024:
                continue
            files_to_fetch.append(item)

        if not files_to_fetch:
            return

        # Step 3: fetch all files concurrently in batches of 10
        semaphore = asyncio.Semaphore(10)

        async def fetch_file(item: Dict):
            async with semaphore:
                try:
                    # Use raw content URL — much faster than the contents API
                    raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{default_branch}/{item['path']}"
                    resp = await client.get(raw_url, timeout=15)
                    if resp.status_code == 200:
                        return item["path"], resp.text
                except Exception:
                    pass
            return None

        tasks = [fetch_file(f) for f in files_to_fetch]
        results = await asyncio.gather(*tasks)

        for result in results:
            if result:
                yield result[0], result[1]


def _check_response(resp: httpx.Response, owner: str, repo: str):
    if resp.status_code in (401, 403, 429):
        raise RuntimeError(
            "GitHub API rate limit exceeded or invalid token. Add a valid GITHUB_TOKEN to backend/.env "
            "(create one at https://github.com/settings/tokens — no scopes needed for public repos)"
        )
    if resp.status_code == 404:
        raise RuntimeError(f"Repository not found or is private: {owner}/{repo}")
    if resp.status_code != 200:
        raise RuntimeError(f"GitHub API error {resp.status_code}: {resp.text[:200]}")


async def load_local_files(base_path: str) -> AsyncGenerator[Tuple[str, str], None]:
    base = Path(base_path)
    skip_dirs = {"node_modules", ".git", "__pycache__", "dist", "build", ".next", "venv", ".venv"}
    for file_path in base.rglob("*"):
        if any(part in skip_dirs for part in file_path.parts):
            continue
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in settings.allowed_ext_list:
            continue
        if file_path.stat().st_size > settings.max_file_size_mb * 1024 * 1024:
            continue
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
            yield str(file_path.relative_to(base)), content
        except Exception:
            continue
