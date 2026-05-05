"""
Basic static analysis: unused variables, simple bug patterns, dependency mapping.
"""
import ast
import re
from typing import List, Dict, Any


def analyze_python(content: str, file_path: str) -> Dict[str, Any]:
    issues = []
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        return {"file_path": file_path, "issues": [{"type": "syntax_error", "message": str(e)}]}

    # Collect assigned names and used names
    assigned = set()
    used = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    assigned.add(target.id)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for arg in node.args.args:
                assigned.add(arg.arg)

    unused = assigned - used - {"_", "__"}
    for var in unused:
        if not var.startswith("_"):
            issues.append({
                "type": "unused_variable",
                "message": f"Variable '{var}' is assigned but never used",
                "severity": "warning",
            })

    # Check for bare except
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            issues.append({
                "type": "bare_except",
                "message": "Bare 'except:' clause catches all exceptions including SystemExit",
                "line": node.lineno,
                "severity": "warning",
            })

    # Check for mutable default arguments
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in node.args.defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues.append({
                        "type": "mutable_default_arg",
                        "message": f"Function '{node.name}' uses mutable default argument",
                        "line": node.lineno,
                        "severity": "error",
                    })

    return {"file_path": file_path, "language": "python", "issues": issues}


def analyze_javascript(content: str, file_path: str) -> Dict[str, Any]:
    issues = []

    # Detect var usage (prefer let/const)
    var_matches = re.finditer(r"\bvar\s+(\w+)", content)
    for m in var_matches:
        line = content[:m.start()].count("\n") + 1
        issues.append({
            "type": "var_usage",
            "message": f"Use 'let' or 'const' instead of 'var' for '{m.group(1)}'",
            "line": line,
            "severity": "warning",
        })

    # Detect == instead of ===
    eq_matches = re.finditer(r"(?<![=!<>])={2}(?!=)", content)
    for m in eq_matches:
        line = content[:m.start()].count("\n") + 1
        issues.append({
            "type": "loose_equality",
            "message": "Use '===' instead of '==' for strict equality",
            "line": line,
            "severity": "warning",
        })

    # Detect console.log
    log_matches = re.finditer(r"\bconsole\.log\b", content)
    for m in log_matches:
        line = content[:m.start()].count("\n") + 1
        issues.append({
            "type": "console_log",
            "message": "Remove console.log before production",
            "line": line,
            "severity": "info",
        })

    return {"file_path": file_path, "language": "javascript", "issues": issues}


def analyze_file(content: str, file_path: str, language: str) -> Dict[str, Any]:
    if language == "python":
        return analyze_python(content, file_path)
    elif language in ("javascript", "typescript"):
        return analyze_javascript(content, file_path)
    return {"file_path": file_path, "language": language, "issues": []}
