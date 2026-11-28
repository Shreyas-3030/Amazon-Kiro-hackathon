# Amazon Kiro Hackathon - Code Necromancer

> **Work in progress.** This README is a temporary placeholder and will be rewritten.

Code Necromancer is a Halloween-themed web app (Kiroween 2026 Costume Contest) that finds dead Python code and shows each piece as a tombstone in a graveyard.

## What it does

1. Paste Python code or upload a `.py` file.
2. The backend analyzes it with Python's `ast` module and finds:
   - unused functions
   - unused imports
   - unreachable code (after `return`, `raise`, `break`, `continue`)
3. Each dead block becomes a tombstone, scaled by its line count.
4. For each tombstone you can:
   - **Bury Forever:** strip the dead code and download a clean `.py` file.
   - **Resurrect:** get an explanation and a refactored snippet. It uses Google Gemini when `GEMINI_API_KEY` is set, and a rule-based fallback otherwise.

## Tech stack

- Python 3.10+, Flask
- `ast` standard library for analysis
- Google Gemini (`google-genai`) with an offline fallback
- Tailwind CSS (CDN) and vanilla JavaScript for the frontend

## API

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/` | Graveyard web interface |
| POST | `/api/analyze` | Find dead code in `{ "code": "..." }` |
| POST | `/api/bury` | Remove selected issues: `{ "code": "...", "issue_ids": [...] }` |
| POST | `/api/resurrect` | Explain and refactor: `{ "snippet": "...", "type": "..." }` |

## Progress

- [x] Analyzer (unused functions, imports, unreachable code)
- [x] Burial engine
- [x] Resurrection engine (Gemini + fallback)
- [x] Flask routes and error handling
- [ ] Frontend graveyard UI (`templates/index.html`)
- [ ] Haunted sample code presets

## Run locally

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Optional: set `GEMINI_API_KEY` in your environment to enable AI resurrection.
