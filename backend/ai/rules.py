"""Language detection and the catalogue of review rule categories."""

from __future__ import annotations

# Rule categories the engine can detect. Each repo can toggle these on/off.
RULE_CATEGORIES: dict[str, str] = {
    "bug": "Logic errors, off-by-one, incorrect conditionals, broken control flow",
    "null_safety": "Null/None/undefined dereferences and unchecked optionals",
    "security": "SQL injection, XSS, command injection, path traversal, SSRF, unsafe deserialization",
    "secrets": "Hardcoded API keys, passwords, tokens, private keys",
    "performance": "N+1 queries, unbounded loops, needless allocations, blocking I/O",
    "error_handling": "Swallowed exceptions, missing error checks, bare except",
    "concurrency": "Race conditions, deadlocks, non-atomic updates",
    "maintainability": "Dead code, duplicated logic, unclear naming, deep nesting",
    "style": "Convention violations that affect readability",
}

DEFAULT_ENABLED = {
    "bug": True,
    "null_safety": True,
    "security": True,
    "secrets": True,
    "performance": True,
    "error_handling": True,
    "concurrency": True,
    "maintainability": True,
    "style": False,  # off by default — noisy
}

_EXT_LANG: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".java": "java",
    ".rb": "ruby",
    ".rs": "rust",
    ".php": "php",
    ".c": "c",
    ".cpp": "cpp",
    ".cs": "csharp",
    ".sql": "sql",
    ".sh": "bash",
}

# Language-specific guidance injected into the prompt to sharpen detection.
LANGUAGE_HINTS: dict[str, str] = {
    "python": (
        "Watch for: mutable default arguments; bare `except:`; SQL built with "
        "f-strings/%-formatting instead of parameterized queries; `subprocess` with "
        "`shell=True` on user input; missing `None` checks; Django/SQLAlchemy N+1 "
        "queries inside loops; `eval`/`exec`/`pickle.loads` on untrusted data."
    ),
    "javascript": (
        "Watch for: `==` vs `===`; unhandled promise rejections; `innerHTML` with "
        "user data (XSS); prototype pollution; missing `await`; `eval`; using "
        "user input in template strings passed to queries."
    ),
    "typescript": (
        "Watch for: `any` hiding type errors; non-null assertions `!` masking null "
        "risks; unhandled promise rejections; `innerHTML`/`dangerouslySetInnerHTML` "
        "with user data; missing exhaustiveness in discriminated unions."
    ),
    "go": (
        "Watch for: ignored `error` return values; `nil` pointer dereferences; "
        "goroutine leaks; missing `defer rows.Close()`; data races on shared maps; "
        "SQL built via string concatenation."
    ),
    "java": (
        "Watch for: `NullPointerException` risks; resource leaks (use try-with-"
        "resources); `Statement` string concatenation (use `PreparedStatement`); "
        "swallowed exceptions; non-thread-safe `SimpleDateFormat`/shared mutable state."
    ),
}


def detect_language(path: str) -> str | None:
    lowered = path.lower()
    for ext, lang in _EXT_LANG.items():
        if lowered.endswith(ext):
            return lang
    return None


def enabled_categories(config: dict | None) -> dict[str, bool]:
    merged = dict(DEFAULT_ENABLED)
    if config:
        for key, value in config.items():
            if key in merged:
                merged[key] = bool(value)
    return merged
