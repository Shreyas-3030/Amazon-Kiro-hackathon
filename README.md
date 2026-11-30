# Code Necromancer

> Raise the dead code. Bury what should rest. Resurrect what deserves a second life.

A Halloween-themed web app that finds dead Python code and lays each piece to rest in a graveyard of tombstones.

**Kiroween 2026 categories:** Costume Contest, Best Student Project

## Features

- **Dead code detection.** Python's `ast` module finds unused imports, unused functions, and unreachable code (statements after `return`, `raise`, `break` or `continue`).
- **The Graveyard.** Every finding becomes a tombstone card, sized in proportion to the number of lines it covers.
- **Bury Forever.** Remove the selected dead code cleanly and download the result as a clean `.py` file.
- **Resurrect.** Get an explanation and a refactored version of a dead snippet from the Google Gemini API. A rule-based fallback keeps this working offline or without an API key.
- **Haunted Sample Code.** One-click presets let you try the graveyard without typing anything. You can also paste code or upload a `.py` file.

## Local Setup

```bash
git clone https://github.com/Shreyas-3030/Amazon-Kiro-hackathon.git
cd Amazon-Kiro-hackathon

python -m venv venv
source venv/bin/activate

pip install -r requirements.txt

export GEMINI_API_KEY="your_api_key_here"

python app.py
```

Then open http://127.0.0.1:5000/ in your browser.

`GEMINI_API_KEY` is optional. Without it, Resurrect uses the offline rule-based fallback. Never commit your key or a `.env` file.

Run the tests with `pytest -v`.

## API

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/` | Graveyard web interface |
| POST | `/api/analyze` | Find dead code in `{ "code": "..." }` |
| POST | `/api/bury` | Remove selected issues: `{ "code": "...", "issue_ids": [...] }` |
| POST | `/api/resurrect` | Explain and refactor: `{ "snippet": "...", "type": "..." }` |

## Built with Kiro

- **`.kiro/steering/`** holds `product.md` and `tech.md`. They set the product vision, the stack, the API contract, and the UI rules that Kiro followed throughout.
- **`.kiro/specs/code-necromancer/`** holds the requirements, design, and task list. Kiro implemented the project task by task from these files.
- **`.kiro/hooks/python-save.json`** is a hook that runs `pytest -q` whenever a Python file is saved, so regressions show up right away.

## Tech Stack

Python 3.10+, Flask, the standard-library `ast` module, Google Gemini (`google-genai`), Tailwind CSS (CDN), and vanilla JavaScript.
