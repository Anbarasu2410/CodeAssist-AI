"""
LLM client supporting OpenAI and Anthropic.
"""
from typing import List, Dict, AsyncGenerator
from app.config import settings


async def chat_completion(messages: List[Dict[str, str]], stream: bool = False) -> str:
    if settings.llm_provider == "anthropic":
        return await _anthropic_chat(messages)
    return await _openai_chat(messages)


async def chat_completion_stream(messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
    """Yield text tokens as they arrive from the LLM."""
    if settings.llm_provider == "anthropic":
        async for token in _anthropic_chat_stream(messages):
            yield token
    else:
        async for token in _openai_chat_stream(messages):
            yield token


async def _openai_chat(messages: List[Dict[str, str]]) -> str:
    import os
    from openai import AsyncOpenAI
    api_key = os.environ.get("OPENAI_API_KEY") or settings.openai_api_key
    base_url = settings.openai_base_url or None
    client = AsyncOpenAI(api_key=api_key, base_url=base_url)
    response = await client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        temperature=0.2,
        max_tokens=2048,
    )
    return response.choices[0].message.content


async def _openai_chat_stream(messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
    import os
    from openai import AsyncOpenAI
    api_key = os.environ.get("OPENAI_API_KEY") or settings.openai_api_key
    base_url = settings.openai_base_url or None
    client = AsyncOpenAI(api_key=api_key, base_url=base_url)
    stream = await client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        temperature=0.2,
        max_tokens=2048,
        stream=True,
    )
    async for chunk in stream:
        token = chunk.choices[0].delta.content
        if token:
            yield token


async def _anthropic_chat(messages: List[Dict[str, str]]) -> str:
    import anthropic
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    system = ""
    filtered = []
    for m in messages:
        if m["role"] == "system":
            system = m["content"]
        else:
            filtered.append(m)
    response = await client.messages.create(
        model=settings.llm_model if "claude" in settings.llm_model else "claude-3-5-sonnet-20241022",
        system=system,
        messages=filtered,
        max_tokens=2048,
    )
    return response.content[0].text


async def _anthropic_chat_stream(messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
    import anthropic
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    system = ""
    filtered = []
    for m in messages:
        if m["role"] == "system":
            system = m["content"]
        else:
            filtered.append(m)
    async with client.messages.stream(
        model=settings.llm_model if "claude" in settings.llm_model else "claude-3-5-sonnet-20241022",
        system=system,
        messages=filtered,
        max_tokens=2048,
    ) as stream:
        async for token in stream.text_stream:
            yield token


SYSTEM_PROMPT = """You are an expert AI code assistant. You help developers understand, debug, and improve codebases.

When answering:
- Reference specific files and line numbers from the provided context
- Be precise and technical
- If you're unsure, say so rather than hallucinating
- Format code examples with proper syntax highlighting
- Keep answers focused and actionable

Context from the codebase will be provided in each message."""
