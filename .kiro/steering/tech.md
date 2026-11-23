---
inclusion: always
---
# Technical Architecture & Standards: Code Necromancer

## Stack & Dependencies
- **Runtime:** Python 3.10+ with Flask (`flask`, `gunicorn` for deployment). Keep `requirements.txt` lightweight and self-contained.
- **Static Analysis Engine:** Use Python's standard library `ast` module—no heavy external linters required. Detect:
  1. Unused functions (`ast.FunctionDef` / `ast.AsyncFunctionDef` never called or referenced, excluding `@app.route` or dunder methods like `__init__`).
  2. Unused imports (`ast.Import` / `ast.ImportFrom` aliases never referenced in the AST).
  3. Unreachable statements (code appearing after `return`, `raise`, `break`, or `continue` inside the same block).
- **AI Resurrection Engine:** Support Google Gemini API (`google-genai` via `GEMINI_API_KEY` environment variable) with a deterministic rule-based fallback so the app works offline or if no API key is configured.
- **Frontend:** Single-page `templates/index.html` using Tailwind CSS (via CDN) and vanilla JavaScript (`fetch` API), zero npm build step required.

## API Contract
- `GET /`: Serves the haunted graveyard web interface.
- `POST /api/analyze`: Accepts JSON `{ "code": "<python_source>" }`, returns `{ "issues": [{ "id", "type", "name", "start_line", "end_line", "line_count", "snippet" }], "summary": { "total_dead_lines", "total_issues" } }`.
- `POST /api/bury`: Accepts JSON `{ "code": "<python_source>", "issue_ids": [...] }`, removes the selected AST nodes cleanly, and returns `{ "cleaned_code": "<updated_source>" }`.
- `POST /api/resurrect`: Accepts JSON `{ "snippet": "<dead_code>", "type": "<issue_type>" }`, returns `{ "explanation": "...", "refactored_code": "..." }`.

## UI & Costume Contest Rules
- Render each detected issue as a tombstone card in a dark graveyard grid, visually scaled in height/prominence by `line_count`.
- Include built-in "Haunted Sample Code" presets so judges can test the graveyard in one click without typing code.
- Never commit `.env` or API keys; keep `.kiro/` tracked in Git at all times.