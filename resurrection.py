"""Resurrection engine: explains dead code and suggests a refactor.

Uses a deterministic rule-based fallback. The Gemini path is added separately
and is only attempted when GEMINI_API_KEY is set (read at call time).
"""

import json
import os

EXIT_STATEMENTS = ("return", "raise", "break", "continue")
GENERIC_EXIT = "return, raise, break, or continue statement"


def _first_line(snippet: str) -> str:
    for line in snippet.splitlines():
        if line.strip():
            return line.strip()
    return snippet.strip() or "(empty snippet)"


def _comment_out(snippet: str) -> str:
    lines = snippet.rstrip("\n").splitlines() or [""]
    return "\n".join(f"# {line}".rstrip() for line in lines)


def fallback_resurrect(snippet: str, issue_type: str, exit_stmt: str = None) -> dict:
    """Deterministic explanation and refactor for a dead-code snippet.

    `exit_stmt` may name the statement (return/raise/break/continue) that makes
    an unreachable block dead; when omitted a generic description is used.
    Always returns non-empty strings.
    """
    snippet = snippet or ""

    if issue_type == "unused_function":
        explanation = (
            "This function is defined but never called in the module. "
            "Consider removing it or hooking it into the codebase if it was intentional."
        )
        refactored = f"# Removed: {_first_line(snippet)} (unused function)"
    elif issue_type == "unused_import":
        explanation = (
            "This import is never referenced. "
            "Unused imports increase load time and reduce clarity."
        )
        refactored = f"# Removed: {_first_line(snippet)} (unused import)"
    elif issue_type == "unreachable_code":
        stmt = exit_stmt if exit_stmt in EXIT_STATEMENTS else None
        stmt_text = f"{stmt} statement" if stmt else GENERIC_EXIT
        explanation = (
            f"These statements appear after a {stmt_text} and will never execute. "
            "They are likely leftover from a refactor."
        )
        refactored = f"# Removed unreachable block:\n{_comment_out(snippet)}"
    else:
        explanation = (
            "This code was flagged as dead and appears to have no effect on the program. "
            "Consider removing it."
        )
        refactored = f"# Removed: {_first_line(snippet)} (dead code)"

    return {"explanation": explanation, "refactored_code": refactored}


GEMINI_MODEL = "gemini-2.0-flash"


def _build_prompt(snippet: str, issue_type: str) -> str:
    return (
        "You are a Python code reviewer. The following snippet was flagged as dead code "
        f"of type '{issue_type}'.\n\n"
        f"Snippet:\n```python\n{snippet}\n```\n\n"
        "Respond with ONLY a JSON object with exactly two string keys: "
        '"explanation" (why this code is dead and why it matters) and '
        '"refactored_code" (a cleaned-up or refactored replacement for the snippet). '
        "Do not include any text outside the JSON object."
    )


def _parse_gemini_json(text: str) -> dict:
    """Parse model output as JSON, tolerating ```json fences. Raises ValueError on bad shape."""
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    data = json.loads(text.strip())
    if not isinstance(data, dict):
        raise ValueError("response is not a JSON object")
    explanation = data.get("explanation")
    refactored = data.get("refactored_code")
    for value in (explanation, refactored):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("missing or empty key")
    return {"explanation": explanation, "refactored_code": refactored}


def _gemini_resurrect(snippet: str, issue_type: str, api_key: str) -> dict:
    from google import genai  # lazy: module must work without the package

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=GEMINI_MODEL, contents=_build_prompt(snippet, issue_type)
    )
    return _parse_gemini_json(response.text)


def resurrect(snippet: str, issue_type: str) -> dict:
    """Return {"explanation": str, "refactored_code": str} for a dead-code snippet."""
    # Read at call time; never hardcode keys.
    api_key = os.environ.get("GEMINI_API_KEY")
    if api_key:
        try:
            return _gemini_resurrect(snippet, issue_type, api_key)
        except Exception:
            pass  # network, quota, import, or parse failure: use the fallback
    return fallback_resurrect(snippet, issue_type)
