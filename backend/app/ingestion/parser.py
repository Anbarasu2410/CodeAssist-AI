"""
Intelligent code parser that splits by functions/classes, not arbitrary chunks.
"""
import ast
import re
from dataclasses import dataclass, field
from typing import List, Optional
from pathlib import Path


@dataclass
class CodeChunk:
    content: str
    file_path: str
    language: str
    chunk_type: str  # "function", "class", "module", "block"
    name: Optional[str] = None
    start_line: int = 0
    end_line: int = 0
    metadata: dict = field(default_factory=dict)


LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".jsx": "javascript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".cpp": "cpp",
    ".c": "c",
    ".h": "c",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".kt": "kotlin",
    ".md": "markdown",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
}

MAX_CHUNK_CHARS = 2000
MIN_CHUNK_CHARS = 50


def detect_language(file_path: str) -> str:
    ext = Path(file_path).suffix.lower()
    return LANGUAGE_MAP.get(ext, "text")


def parse_python(content: str, file_path: str) -> List[CodeChunk]:
    chunks = []
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return _fallback_chunk(content, file_path, "python")

    lines = content.splitlines()

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = node.lineno - 1
            end = node.end_lineno
            chunk_content = "\n".join(lines[start:end])
            chunk_type = "class" if isinstance(node, ast.ClassDef) else "function"

            if len(chunk_content) < MIN_CHUNK_CHARS:
                continue

            # Add docstring to metadata if present
            docstring = ast.get_docstring(node) or ""
            chunks.append(CodeChunk(
                content=chunk_content,
                file_path=file_path,
                language="python",
                chunk_type=chunk_type,
                name=node.name,
                start_line=start + 1,
                end_line=end,
                metadata={"docstring": docstring},
            ))

    # If no top-level chunks found, treat whole file as one chunk
    if not chunks:
        return _fallback_chunk(content, file_path, "python")

    return chunks


def parse_generic(content: str, file_path: str, language: str) -> List[CodeChunk]:
    """
    Generic parser using regex patterns for JS/TS/Java/Go/etc.
    Splits on function/class declarations.
    """
    patterns = {
        "javascript": [
            r"((?:export\s+)?(?:async\s+)?function\s+\w+[^{]*\{)",
            r"((?:export\s+)?class\s+\w+[^{]*\{)",
            r"((?:const|let|var)\s+\w+\s*=\s*(?:async\s*)?\([^)]*\)\s*=>)",
        ],
        "typescript": [
            r"((?:export\s+)?(?:async\s+)?function\s+\w+[^{]*\{)",
            r"((?:export\s+)?(?:abstract\s+)?class\s+\w+[^{]*\{)",
            r"((?:export\s+)?interface\s+\w+[^{]*\{)",
            r"((?:const|let|var)\s+\w+\s*=\s*(?:async\s*)?\([^)]*\)\s*=>)",
        ],
        "java": [
            r"((?:public|private|protected|static|\s)+[\w<>\[\]]+\s+\w+\s*\([^)]*\)\s*(?:throws\s+\w+)?\s*\{)",
            r"((?:public|private|protected)?\s*(?:abstract\s+)?class\s+\w+[^{]*\{)",
        ],
        "go": [
            r"(func\s+(?:\(\w+\s+\*?\w+\)\s+)?\w+\s*\([^)]*\)[^{]*\{)",
        ],
    }

    lang_patterns = patterns.get(language, [])
    if not lang_patterns:
        return _fallback_chunk(content, file_path, language)

    lines = content.splitlines()
    split_points = [0]

    for pattern in lang_patterns:
        for m in re.finditer(pattern, content, re.MULTILINE):
            line_num = content[:m.start()].count("\n")
            split_points.append(line_num)

    split_points = sorted(set(split_points))
    split_points.append(len(lines))

    chunks = []
    for i in range(len(split_points) - 1):
        start = split_points[i]
        end = split_points[i + 1]
        chunk_content = "\n".join(lines[start:end]).strip()
        if len(chunk_content) < MIN_CHUNK_CHARS:
            continue
        # Split oversized chunks
        for sub in _split_large(chunk_content, file_path, language, start):
            chunks.append(sub)

    return chunks if chunks else _fallback_chunk(content, file_path, language)


def _split_large(content: str, file_path: str, language: str, base_line: int) -> List[CodeChunk]:
    """Split chunks that exceed MAX_CHUNK_CHARS into smaller pieces."""
    if len(content) <= MAX_CHUNK_CHARS:
        return [CodeChunk(
            content=content,
            file_path=file_path,
            language=language,
            chunk_type="block",
            start_line=base_line,
            end_line=base_line + content.count("\n"),
        )]

    lines = content.splitlines()
    result = []
    current_lines = []
    current_len = 0
    start = base_line

    for i, line in enumerate(lines):
        current_lines.append(line)
        current_len += len(line) + 1
        if current_len >= MAX_CHUNK_CHARS:
            chunk_text = "\n".join(current_lines)
            result.append(CodeChunk(
                content=chunk_text,
                file_path=file_path,
                language=language,
                chunk_type="block",
                start_line=start,
                end_line=start + len(current_lines),
            ))
            start += len(current_lines)
            current_lines = []
            current_len = 0

    if current_lines:
        result.append(CodeChunk(
            content="\n".join(current_lines),
            file_path=file_path,
            language=language,
            chunk_type="block",
            start_line=start,
            end_line=start + len(current_lines),
        ))

    return result


def _fallback_chunk(content: str, file_path: str, language: str) -> List[CodeChunk]:
    return _split_large(content, file_path, language, 1)


def parse_file(content: str, file_path: str) -> List[CodeChunk]:
    language = detect_language(file_path)
    if language == "python":
        return parse_python(content, file_path)
    elif language in ("javascript", "typescript"):
        return parse_generic(content, file_path, language)
    elif language in ("java", "go"):
        return parse_generic(content, file_path, language)
    else:
        return _fallback_chunk(content, file_path, language)
