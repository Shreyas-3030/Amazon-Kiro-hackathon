# Implementation Plan: Code Necromancer

## Overview

Implement a Python Flask application that performs static dead-code analysis on submitted Python source files and presents findings through a Halloween-themed graveyard UI. The implementation is split into project scaffolding, three backend engine modules, Flask route wiring, a single-page frontend, and a full test suite (property-based, unit, and integration).

## Tasks

- [ ] 1. Project scaffolding
  - Create the top-level directory structure: `templates/`, `tests/`, `static/` (empty, for future assets).
  - Create `requirements.txt` listing `flask`, `gunicorn`, `google-genai`, and `hypothesis` (for property tests).
  - Create `.gitignore` excluding `.env`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, and `*.egg-info/`.
  - Create a minimal `app.py` that initialises a Flask application instance and reads `GEMINI_API_KEY` from the environment; leave route stubs as `# TODO`.
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

- [ ] 2. Static analysis engine
  - [ ] 2.1 Implement `analyzer.py` — reference collector and unused function detector
    - Define `analyze(code: str) -> dict` as the public entry point.
    - Walk all `ast.Name` (ctx=Load) and `ast.Attribute` nodes to build a referenced-names set; also collect called function names from `ast.Call` nodes.
    - Visit every top-level `ast.FunctionDef` / `ast.AsyncFunctionDef`; flag as unused if the name is not in the referenced-names set, has no `@app.route` decorator, and is not dunder-named.
    - Construct Issue objects with `id`, `type`, `name`, `start_line`, `end_line`, `line_count`, and `snippet` fields per the data model in the design.
    - _Requirements: 1.1, 1.2, 1.5_

  - [ ] 2.2 Implement `analyzer.py` — unused import detector and unreachable statement detector
    - Visit every `ast.Import` and `ast.ImportFrom` node; resolve effective alias names; flag aliases not present in the referenced-names set.
    - For each statement list (`Module.body`, function/if/for/while/with/try branch bodies), locate the first `Return`/`Raise`/`Break`/`Continue`; group all subsequent statements into a single unreachable-code Issue.
    - Build and return the final `{"issues": [...], "summary": {"total_dead_lines": int, "total_issues": int}}` dict.
    - _Requirements: 1.1, 1.3, 1.4, 1.5, 1.6_

  - [ ]* 2.3 Write property tests for analyzer (Properties 1–4)
    - **Property 1: Unused function detection is exhaustive and precise** — generate modules with known unused/used functions and assert exact issue membership.
    - **Property 2: Unused import detection is exhaustive and precise** — generate modules with known unused/used imports and assert exact issue membership.
    - **Property 3: Issue field invariants** — for any generated module, every returned Issue must satisfy `line_count == end_line - start_line + 1`, `start_line >= 1`, `end_line >= start_line`, and `id == "{type}:{name}:{start_line}"`.
    - **Property 4: Summary consistency** — `total_issues == len(issues)` and `total_dead_lines == sum(i["line_count"] for i in issues)`.
    - Use a Hypothesis composite strategy that assembles syntactically valid modules from import statements, function definitions, and optional calls.
    - _Requirements: 1.2, 1.3, 1.5, 1.6_

  - [ ]* 2.4 Write unit tests for `analyzer.py` (`tests/test_analyzer.py`)
    - Verify empty-issues result for a fully-used module.
    - Verify `@app.route`-decorated functions are NOT flagged.
    - Verify dunder methods are NOT flagged.
    - Verify unreachable code after `return`, `raise`, `break`, and `continue` each produce exactly one issue.
    - Verify syntax-error source raises the expected `SyntaxError`-related response.
    - Verify `line_count` and `snippet` correctness against a known fixture.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8_

- [ ] 3. Burial engine
  - [ ] 3.1 Implement `burial.py`
    - Define `bury(code: str, issue_ids: list[str]) -> dict` as the public entry point.
    - Re-analyse `code` to resolve the current authoritative issue list; match supplied IDs against it (unrecognised IDs are silently ignored).
    - Build the set of `[start_line, end_line]` ranges to delete; merge overlapping or adjacent ranges.
    - Reconstruct cleaned source by keeping only lines outside any delete range; collapse runs of more than two consecutive blank lines.
    - Return `{"cleaned_code": str}`.
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [ ]* 3.2 Write property tests for burial engine (Properties 5–6)
    - **Property 5: Burial preserves non-selected code** — for any source and any subset of issue IDs, lines outside the selected ranges appear verbatim and in original order in `cleaned_code`.
    - **Property 6: Empty burial is identity** — `bury(code, [])["cleaned_code"] == code` for any valid Python source.
    - _Requirements: 2.1, 2.2, 2.3_

  - [ ]* 3.3 Write unit tests for `burial.py` (`tests/test_burial.py`)
    - Verify empty `issue_ids` returns original source unchanged.
    - Verify burying all issues from a known fixture produces source with none of those lines.
    - Verify unaffected lines appear verbatim in output.
    - Verify unknown `issue_ids` do not raise errors.
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

- [ ] 4. Resurrection engine
  - [ ] 4.1 Implement `resurrection.py` — fallback engine and entry point
    - Define `resurrect(snippet: str, issue_type: str) -> dict` as the public entry point.
    - Implement `fallback_resurrect(snippet, issue_type)` with deterministic templates for `unused_function`, `unused_import`, and `unreachable_code` per the design table.
    - Wire the entry point to call the fallback when `GEMINI_API_KEY` is absent.
    - _Requirements: 3.1, 3.3, 3.4_

  - [ ] 4.2 Implement `resurrection.py` — Gemini API path
    - When `GEMINI_API_KEY` is set, call `google.genai.Client(api_key=...).models.generate_content(model="gemini-2.0-flash", contents=prompt)`.
    - Parse the JSON response for `explanation` and `refactored_code` keys; on any exception (network, quota, parse failure) fall through to the fallback silently.
    - _Requirements: 3.2, 3.3_

  - [ ]* 4.3 Write property test for resurrection fallback (Property 7)
    - **Property 7: Fallback resurrection produces non-empty output for all types** — for any `issue_type` in `{"unused_function", "unused_import", "unreachable_code"}` and any non-empty snippet, `fallback_resurrect` returns non-empty `explanation` and `refactored_code`.
    - _Requirements: 3.3, 3.4_

  - [ ]* 4.4 Write unit tests for `resurrection.py` (`tests/test_resurrection.py`)
    - Verify fallback returns non-empty strings for all three issue types.
    - Verify fallback output for each type contains relevant keywords.
    - Verify that when `GEMINI_API_KEY` is absent the fallback is used (mock `genai.Client`).
    - Verify that a Gemini API exception triggers the fallback (mock to raise `Exception`).
    - _Requirements: 3.2, 3.3, 3.4_

- [ ] 5. Checkpoint — backend engines complete
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 6. Flask routes and error handling
  - [ ] 6.1 Implement `GET /` route in `app.py`
    - Return `render_template("index.html")`.
    - _Requirements: 4.1_

  - [ ] 6.2 Implement `POST /api/analyze` route in `app.py`
    - Validate that `code` is present and is a string; return HTTP 400 with `{"error": "..."}` if not.
    - Call `analyzer.analyze(code)`; catch `SyntaxError` and return HTTP 422 with `{"error": "Syntax error at line N: <message>"}`.
    - Return the analysis dict as JSON 200.
    - _Requirements: 1.1, 1.7, 1.8_

  - [ ] 6.3 Implement `POST /api/bury` route in `app.py`
    - Validate that `code` is a string and `issue_ids` is a list; return HTTP 400 if not.
    - Call `burial.bury(code, issue_ids)` and return the result as JSON 200.
    - _Requirements: 2.1, 2.5_

  - [ ] 6.4 Implement `POST /api/resurrect` route in `app.py`
    - Validate that `snippet` and `type` are present strings and that `type` is one of the three recognised values; return HTTP 400 if not.
    - Call `resurrection.resurrect(snippet, issue_type)` and return the result as JSON 200.
    - _Requirements: 3.1, 3.5_

- [ ] 7. Frontend — `templates/index.html`
  - [ ] 7.1 Build the static shell: header, code editor, and preset bar
    - Create `templates/index.html` with Tailwind CSS loaded from CDN (no build step).
    - Apply a dark Halloween theme: dark background, graveyard-appropriate typography (`font-mono` / serif headings), tombstone-shaped decorative elements.
    - Add a `<textarea>` code editor and a file-upload `<input type="file" accept=".py">` that reads the file and populates the textarea without a page reload.
    - Add at least two Sample Preset buttons (labels: "Dead Function Manor" and "Import Graveyard") that set the textarea to the corresponding built-in Python snippets.
    - _Requirements: 4.1, 4.3, 4.7, 4.8_

  - [ ] 7.2 Implement the Analyze flow and Graveyard grid
    - Add an "Analyze" button that POSTs to `/api/analyze` and shows a loading indicator while awaiting the response.
    - On success, dynamically build the Graveyard grid: one tombstone `<div>` card per Issue, with `min-height` proportional to `line_count` (capped at a reasonable maximum).
    - Each tombstone displays the Issue `name`, `type` badge, and line range.
    - On API error, display the `error` message in a dismissible banner.
    - _Requirements: 4.2, 4.3, 4.9, 4.10_

  - [ ] 7.3 Implement tombstone click-to-inspect, Resurrect action, and Bury Forever action
    - Clicking a tombstone opens a detail panel/modal showing `snippet`, `type`, `name`, `start_line`, and `end_line`.
    - The detail panel has a "Resurrect" button that POSTs to `/api/resurrect` with the issue's `snippet` and `type`, shows a loading indicator, then displays `explanation` and `refactored_code` in the panel. Cache results in `resurrectionCache` to avoid redundant calls.
    - Add a checkbox (or "Bury" toggle) per tombstone; a "Bury Selected" action bar POSTs to `/api/bury` with `currentCode` and all checked `issue_ids`, then triggers a `<a download>` browser download of the returned `cleaned_code` as a `.py` file.
    - Maintain in-browser state: `currentCode`, `issues`, `selectedIds`, `resurrectionCache`.
    - _Requirements: 4.4, 4.5, 4.6, 4.9, 4.10, 2.6_

- [ ] 8. Integration tests (`tests/test_integration.py`)
  - [ ]* 8.1 Write integration tests via Flask test client
    - Verify HTTP 400 for missing `code` on `POST /api/analyze`.
    - Verify HTTP 422 for syntactically invalid Python on `POST /api/analyze`.
    - Verify HTTP 400 for missing `snippet` or `type` on `POST /api/resurrect`.
    - Verify HTTP 400 for missing `code` or `issue_ids` on `POST /api/bury`.
    - Verify full analyze → bury round trip on each Sample Preset: output is valid Python with fewer lines than input.
    - _Requirements: 1.7, 1.8, 2.5, 3.5_

- [ ] 9. Final checkpoint — full test suite passes
  - Ensure all tests pass (`pytest tests/`), ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP.
- Each task references specific requirements for traceability.
- Property tests live in `tests/test_properties.py`; unit tests in separate per-module files; integration tests in `tests/test_integration.py`.
- The Hypothesis composite strategy for Python source generation is defined once in `tests/test_properties.py` and shared across all property tests.
- Checkpoints (tasks 5 and 9) confirm incremental correctness before proceeding.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["2.2"] },
    { "id": 3, "tasks": ["2.3", "2.4", "3.1"] },
    { "id": 4, "tasks": ["3.2", "3.3", "4.1"] },
    { "id": 5, "tasks": ["4.2"] },
    { "id": 6, "tasks": ["4.3", "4.4"] },
    { "id": 7, "tasks": ["5"] },
    { "id": 8, "tasks": ["6.1", "6.2", "6.3", "6.4"] },
    { "id": 9, "tasks": ["7.1"] },
    { "id": 10, "tasks": ["7.2"] },
    { "id": 11, "tasks": ["7.3"] },
    { "id": 12, "tasks": ["8.1"] },
    { "id": 13, "tasks": ["9"] }
  ]
}
```
