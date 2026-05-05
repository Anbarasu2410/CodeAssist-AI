"""
NLP intent classification and entity extraction.
"""
import re
from typing import Dict, Any, List, Tuple
from enum import Enum


class Intent(str, Enum):
    EXPLAIN = "explain"
    DEBUG = "debug"
    OPTIMIZE = "optimize"
    SEARCH = "search"
    SUMMARIZE = "summarize"
    REFACTOR = "refactor"
    LIST = "list"
    DEPENDENCIES = "dependencies"
    GENERAL = "general"


# Keyword patterns for intent classification
INTENT_PATTERNS = {
    Intent.EXPLAIN: [
        r"\bexplain\b", r"\bwhat does\b", r"\bhow does\b", r"\bwhat is\b",
        r"\bdescribe\b", r"\bunderstand\b", r"\bwalk me through\b",
    ],
    Intent.DEBUG: [
        r"\bbug\b", r"\berror\b", r"\bfix\b", r"\bissue\b", r"\bproblem\b",
        r"\bcrash\b", r"\bfail\b", r"\bwrong\b", r"\bbroken\b", r"\bdebug\b",
    ],
    Intent.OPTIMIZE: [
        r"\boptimize\b", r"\bperformance\b", r"\bslow\b", r"\bspeed up\b",
        r"\befficient\b", r"\bimprove\b",
    ],
    Intent.SUMMARIZE: [
        r"\bsummarize\b", r"\boverview\b", r"\bsummary\b", r"\bproject\b.*\babout\b",
        r"\bwhat.*project\b",
    ],
    Intent.REFACTOR: [
        r"\brefactor\b", r"\bclean up\b", r"\brewrite\b", r"\bimprove.*code\b",
        r"\bbetter.*way\b",
    ],
    Intent.LIST: [
        r"\blist\b", r"\bshow.*files\b", r"\bwhat files\b", r"\ball files\b",
    ],
    Intent.DEPENDENCIES: [
        r"\bdependenc\b", r"\bimport\b", r"\bpackage\b", r"\bmodule\b",
    ],
    Intent.SEARCH: [
        r"\bfind\b", r"\bwhere\b", r"\bsearch\b", r"\blocate\b", r"\bwhich file\b",
    ],
}


def classify_intent(query: str) -> Intent:
    query_lower = query.lower()
    scores = {intent: 0 for intent in Intent}

    for intent, patterns in INTENT_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, query_lower):
                scores[intent] += 1

    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else Intent.GENERAL


def extract_entities(query: str) -> Dict[str, List[str]]:
    """Extract file names, function names, and variable names from query."""
    entities = {"files": [], "functions": [], "variables": []}

    # File patterns: something.py, path/to/file.ts
    files = re.findall(r"\b[\w/.-]+\.\w{1,5}\b", query)
    entities["files"] = [f for f in files if "." in f and not f.startswith(".")]

    # Function patterns: camelCase, snake_case followed by ()
    functions = re.findall(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*\(\)", query)
    entities["functions"] = functions

    # Quoted identifiers
    quoted = re.findall(r"['\"`]([^'\"` ]+)['\"`]", query)
    entities["variables"] = quoted

    return entities


def route_to_tool(intent: Intent, entities: Dict[str, List[str]], query: str) -> Tuple[str, Dict]:
    """Map intent + entities to the appropriate tool and args."""
    if intent == Intent.LIST:
        return "list_files", {}

    if intent == Intent.SUMMARIZE:
        if entities["files"]:
            return "summarize_file", {"file_path": entities["files"][0]}
        return "search_code", {"query": query}

    if intent == Intent.EXPLAIN:
        if entities["functions"]:
            return "explain_function", {"function_name": entities["functions"][0]}
        if entities["files"]:
            return "summarize_file", {"file_path": entities["files"][0]}
        return "search_code", {"query": query}

    if intent == Intent.DEBUG:
        return "search_code", {"query": query}

    if intent == Intent.REFACTOR:
        return "search_code", {"query": query}

    if intent == Intent.DEPENDENCIES:
        if entities["files"]:
            return "get_dependencies", {"file_path": entities["files"][0]}
        return "search_code", {"query": query}

    return "search_code", {"query": query}
