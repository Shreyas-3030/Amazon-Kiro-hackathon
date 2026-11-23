# Design Document

## Overview

Code Necromancer is a single-server Python Flask application that performs static dead-code analysis on submitted Python source files and presents findings through a Halloween-themed graveyard UI. Users paste or upload `.py` code; the backend parses it with Python's `ast` module and returns a list of dead-code issues. Each issue is rendered as a tombstone card in the browser. Users can selectively remove (bury) issues to download a cleaned file, or trigger AI-powered (Gemini) resurrection to get an explanation and refactored snippet. The system works fully offline via a deterministic fallback when no Gemini API key is present.

---

## Architecture

The application follows a thin three-layer architecture:

```
Browser (Tailwind + Vanilla JS)
        │  fetch (JSON)
        ▼
Flask Application (app.py)
   ├── GET  /             → serves templates/index.html
   ├── POST /api/analyze  → Analyzer
   ├── POST /api/bury     → Burial_Engine
   └── POST /api/resurrect→ Resurrection_Engine
        │
        ├── analyzer.py        (ast.NodeVisitor — issue detection)
        ├── burial.py          (line-range removal — issue stripping)
        └── resurrection.py    (Gemini API + Fallback_Engine)
```

All server-side logic is stateless per request — no database or session state is maintained. Issue IDs are computed deterministically from the analysis result and embedded in the browser's in-memory state between `/api/analyze` and `/api/bury` calls.

### Key Design Decisions

**Line-range burial over `ast.unparse`**: Removing nodes via `ast.NodeTransformer` and re-serialising with `ast.unparse` would strip all comments and collapse blank lines, destroying code formatting. Instead, the Burial_Engine identifies the `start_line`/`end_line` for each selected issue and deletes those line ranges directly from the original source string. This preserves all unaffected formatting and comments.

**Module-scope analysis only**: The Analyzer operates at the top-level module scope. Nested functions and class methods are visited for `ast.Name` reference collection but are not themselves candidates for the "unused function" check (which only applies to top-level `FunctionDef`/`AsyncFunctionDef` nodes not decorated with `@app.route` and not dunder-named). This matches the stated requirements without over-engineering scope tracking.

**Deterministic issue IDs**: Each issue `id` is a stable string formed as `{type}:{name}:{start_line}`, making it safe for the browser to reference across the analyze → bury flow without a server session.

---

## Components and Interfaces

### 1. Flask Application (`app.py`)

Mounts the three API routes and serves the static HTML template. Reads `GEMINI_API_KEY` from environment at startup and passes it to the Resurrection_Engine.

```python
GET  /                   → render_template("index.html")
POST /api/analyze        → analyzer.analyze(code: str) → dict
POST /api/bury           → burial.bury(code: str, issue_ids: list[str]) → dict
POST /api/resurrect      → resurrection.resurrect(snippet: str, type: str) → dict
```

Request validation (presence and type of required fields) is performed in the route handlers before delegating to the engine modules.

### 2. Analyzer (`analyzer.py`)

**Entry point**: `analyze(code: str) -> dict`

Returns `{"issues": [...], "summary": {"total_dead_lines": int, "total_issues": int}}`.

Internally uses three `ast.NodeVisitor` passes (or a single combined pass) over the parsed `ast.Module`:

#### 2a. Reference Collector
Walks all `ast.Name` nodes (with `ctx=Load`) and `ast.Attribute` nodes to build a set of all referenced names. Also collects all `ast.Call` nodes to identify called function names.

#### 2b. Unused Function Detector
Visits every top-level `ast.FunctionDef` and `ast.AsyncFunctionDef`. A function is flagged as unused if:
- Its `name` is not in the referenced-names set.
- It has no decorator whose `id` or `attr` is `"route"` (covers `@app.route`).
- Its name does not match the pattern `__*__` (dunder methods).

#### 2c. Unused Import Detector
Visits every `ast.Import` and `ast.ImportFrom` node. For each alias in the node:
- The effective name is `alias.asname` if present, otherwise `alias.name` (taking only the first dotted component for `import os.path` → `os`).
- The alias is flagged as unused if its effective name is not in the referenced-names set.

**Note**: Each `ast.Import` node may contain multiple aliases (e.g., `import os, sys`). When only some aliases are unused, the issue covers only those aliases; `start_line`/`end_line` are set to the line of the parent `Import` node, and `name` lists the unused alias names joined with `, `.

#### 2d. Unreachable Statement Detector
For every statement list (`body` of `Module`, `FunctionDef`, `AsyncFunctionDef`, `If`, `For`, `While`, `With`, `Try` branches), scans for the first occurrence of `Return`, `Raise`, `Break`, or `Continue`. Any statements after that node in the same list are grouped into a single unreachable-code issue spanning their combined line range.

#### Issue Object Construction
```python
{
    "id":         "{type}:{name}:{start_line}",
    "type":       "unused_function" | "unused_import" | "unreachable_code",
    "name":       str,          # function name, import alias(es), or "unreachable block"
    "start_line": int,          # 1-indexed, from ast node's lineno
    "end_line":   int,          # 1-indexed, from ast node's end_lineno
    "line_count": int,          # end_line - start_line + 1
    "snippet":    str           # source lines[start_line-1 : end_line]
}
```

### 3. Burial Engine (`burial.py`)

**Entry point**: `bury(code: str, issue_ids: list[str]) -> dict`

Returns `{"cleaned_code": str}`.

Algorithm:
1. Re-analyse `code` to resolve the full set of current issues (so IDs stay consistent).
2. Build a set of line ranges to delete from the matched issues.
3. Where multiple issues have overlapping or adjacent ranges, merge them.
4. Reconstruct the cleaned source by keeping only lines not covered by any range to delete.
5. Strip any run of more than two consecutive blank lines created by the removal (cosmetic cleanup).

This line-range approach preserves all comments, blank lines, and formatting in the surviving code.

**Unknown `issue_ids`** are silently ignored (the re-analysis step produces the authoritative issue list; unrecognised IDs simply don't match anything).

### 4. Resurrection Engine (`resurrection.py`)

**Entry point**: `resurrect(snippet: str, issue_type: str) -> dict`

Returns `{"explanation": str, "refactored_code": str}`.

```
if GEMINI_API_KEY:
    try:
        result = gemini_resurrect(snippet, issue_type)
    except Exception:
        result = fallback_resurrect(snippet, issue_type)
else:
    result = fallback_resurrect(snippet, issue_type)
```

#### Gemini Path
Uses `google.genai.Client(api_key=GEMINI_API_KEY).models.generate_content(model="gemini-2.0-flash", contents=prompt)`. The prompt instructs Gemini to return a JSON object with `explanation` and `refactored_code` keys and specifies the issue type for context. The response text is parsed as JSON; if parsing fails the fallback is invoked.

#### Fallback Engine
A deterministic rule-based lookup keyed on `issue_type`:

| `issue_type`        | Explanation template                                                     | Refactored code template                                      |
|---------------------|--------------------------------------------------------------------------|---------------------------------------------------------------|
| `unused_function`   | "This function is defined but never called in the module. Consider removing it or hooking it into the codebase if it was intentional." | `# Removed: {snippet_first_line} (unused function)` |
| `unused_import`     | "This import is never referenced. Unused imports increase load time and reduce clarity." | `# Removed: {snippet} (unused import)` |
| `unreachable_code`  | "These statements appear after a {exit_stmt} and will never execute. They are likely leftover from a refactor." | `# Removed unreachable block:\n# {snippet_commented}` |

The fallback always returns non-empty strings for all three supported types.

### 5. Frontend (`templates/index.html`)

A single HTML file served by Flask. No build step — Tailwind CSS is loaded from CDN.

Key sections:
- **Header**: App name, tagline, and file-upload button.
- **Code Editor**: `<textarea>` for pasting code; also populated by file upload and preset buttons.
- **Sample Presets bar**: Two `<button>` elements that set the textarea content to built-in snippets.
- **Analyze button**: POSTs to `/api/analyze` and renders the Graveyard.
- **Graveyard grid**: Dynamically built `<div>` cards (tombstones) using JavaScript.
- **Tombstone card**: Shows name, type badge, line range, and action buttons. Card `min-height` is proportional to `line_count` (capped at a max to prevent extreme heights).
- **Detail modal/panel**: Shows snippet, full metadata, Resurrect output, and Bury checkbox.
- **Action bar**: "Bury Selected" button triggers `/api/bury` and initiates download.

---

## Data Models

### Issue (returned by `/api/analyze` and carried in browser state)

```json
{
  "id":         "unused_function:my_func:14",
  "type":       "unused_function",
  "name":       "my_func",
  "start_line": 14,
  "end_line":   22,
  "line_count": 9,
  "snippet":    "def my_func():\n    pass\n"
}
```

| Field        | Type   | Description                                      |
|--------------|--------|--------------------------------------------------|
| `id`         | string | Stable identifier: `{type}:{name}:{start_line}`  |
| `type`       | string | `"unused_function"`, `"unused_import"`, or `"unreachable_code"` |
| `name`       | string | Function name, import alias(es), or `"unreachable block"` |
| `start_line` | int    | 1-indexed first line of the dead-code block      |
| `end_line`   | int    | 1-indexed last line of the dead-code block       |
| `line_count` | int    | `end_line - start_line + 1`                      |
| `snippet`    | string | Raw source lines of the dead-code block          |

### AnalyzeResponse (returned by `/api/analyze`)

```json
{
  "issues": [ /* Issue[] */ ],
  "summary": {
    "total_dead_lines": 42,
    "total_issues": 5
  }
}
```

### BuryRequest / BuryResponse

```json
// Request
{ "code": "<python_source>", "issue_ids": ["unused_function:foo:5"] }

// Response
{ "cleaned_code": "<updated_source>" }
```

### ResurrectRequest / ResurrectResponse

```json
// Request
{ "snippet": "import os\n", "type": "unused_import" }

// Response
{ "explanation": "...", "refactored_code": "..." }
```

### Error Response (all endpoints)

```json
{ "error": "<description>" }
```

HTTP status codes: `400` for missing/invalid request fields; `422` for source code parse errors.

### In-Browser State (JavaScript)

```js
{
  currentCode: string,          // last submitted source
  issues: Issue[],              // last analyze result
  selectedIds: Set<string>,     // issue_ids checked for burial
  resurrectionCache: Map<string, { explanation, refactored_code }>
}
```

No localStorage or cookies — state resets on page reload, keeping the app simple.

### Sample Presets (bundled in HTML)

Two hard-coded Python strings embedded as JavaScript constants in the HTML:

**Preset 1 — "Dead Function Manor"**: A module with two unused functions, one used function, one unused import, and a small unreachable block.

**Preset 2 — "Import Graveyard"**: A module with five unused imports, one `@app.route`-decorated function (should NOT be flagged), and unreachable statements after a `return`.

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Unused function detection is exhaustive and precise

*For any* valid Python module source string, every top-level function that is never referenced by name anywhere in the module AND is not an `@app.route`-decorated function AND is not a dunder method SHALL appear in the issues list as `"unused_function"`, and no function that is referenced, decorated with `@app.route`, or dunder-named SHALL appear.

**Validates: Requirements 1.2**

### Property 2: Unused import detection is exhaustive and precise

*For any* valid Python module source string, every imported alias that is never referenced by name in the module's AST SHALL appear in the issues list as `"unused_import"`, and no alias that is referenced elsewhere in the module SHALL appear.

**Validates: Requirements 1.3**

### Property 3: Issue field invariants

*For any* issue returned by the Analyzer, the following invariants SHALL hold: `line_count == end_line - start_line + 1`, `start_line >= 1`, `end_line >= start_line`, `id == "{type}:{name}:{start_line}"`, and `snippet` contains exactly `line_count` lines of the original source.

**Validates: Requirements 1.5**

### Property 4: Summary consistency

*For any* analyze response, `summary.total_issues` SHALL equal `len(issues)` and `summary.total_dead_lines` SHALL equal the sum of `line_count` across all issues.

**Validates: Requirements 1.6**

### Property 5: Burial preserves non-selected code

*For any* valid Python source and any subset of issue IDs returned by analyzing that source, burying the selected IDs SHALL produce a cleaned source that contains all lines of the original that do not fall within any selected issue's `[start_line, end_line]` range, in their original order.

**Validates: Requirements 2.1, 2.2**

### Property 6: Empty burial is identity

*For any* valid Python source string, calling `bury` with an empty `issue_ids` list SHALL return the original source unchanged.

**Validates: Requirements 2.3**

### Property 7: Fallback resurrection produces non-empty output for all types

*For any* `issue_type` value in `{"unused_function", "unused_import", "unreachable_code"}` and any non-empty snippet string, the Fallback_Engine SHALL return both a non-empty `explanation` and a non-empty `refactored_code`.

**Validates: Requirements 3.3, 3.4**

---

## Error Handling

### Input Validation (all endpoints)
Route handlers validate the JSON body before passing to engine functions. Missing fields or wrong types return HTTP 400 with `{"error": "<field> is required and must be a <type>"}`.

### AST Parse Errors (`/api/analyze`)
`ast.parse()` raises `SyntaxError` on invalid Python. The route handler catches this and returns HTTP 422 with `{"error": "Syntax error at line N: <message>"}`.

### Gemini API Failures (`/api/resurrect`)
Any exception from the `google.genai` call (network errors, quota exceeded, invalid key, malformed response, JSON parse failure on the response) triggers the fallback silently. The response always returns HTTP 200 with valid `explanation` and `refactored_code` — the caller cannot distinguish Gemini from fallback, which keeps the UI simple.

### Unrecognised Issue IDs (`/api/bury`)
If a submitted `issue_id` does not match any issue found by re-analysing the submitted code, it is silently ignored. This handles stale IDs (e.g., client sent IDs from a previous analysis of different code) without causing errors.

### Large Input Guard
No explicit size limit is imposed by the app itself; operators can set `--timeout` via gunicorn for runaway parsing. The `ast.parse` call is bounded by Python's own recursion limit for deeply nested code.

### Frontend Error Display
All `fetch` calls check `response.ok`. On failure, the error `message` from the JSON body is displayed in a dismissible banner at the top of the graveyard area, and the loading indicator is hidden.

---

## Testing Strategy

### Unit Tests

Unit tests cover the three backend engine modules in isolation using `pytest`.

**Analyzer tests** (`tests/test_analyzer.py`):
- Verify that a module with no dead code returns an empty `issues` array.
- Verify that `@app.route`-decorated functions are NOT flagged.
- Verify that dunder methods are NOT flagged.
- Verify that unreachable code after `return`, `raise`, `break`, and `continue` each produce one issue.
- Verify that a syntax-error source raises the expected exception.
- Verify `line_count` and `snippet` correctness for a known fixture.

**Burial Engine tests** (`tests/test_burial.py`):
- Verify that burying an empty list returns the original source unchanged.
- Verify that burying all issues from a known fixture returns source with no dead-code lines.
- Verify that lines not in any selected issue are present verbatim in the output.
- Verify that unknown issue IDs do not cause errors.

**Resurrection Engine tests** (`tests/test_resurrection.py`):
- Verify fallback returns non-empty strings for all three issue types.
- Verify fallback output for each type contains relevant keywords (e.g., `"unused"`, `"unreachable"`).
- Verify that when `GEMINI_API_KEY` is absent the fallback is always used (mock `genai.Client`).
- Verify that a Gemini API exception triggers the fallback (mock to raise `Exception`).

### Property-Based Tests

Property-based testing is applied to the core analysis and burial logic, which are pure functions over string inputs with clear universal invariants. The testing library is [Hypothesis](https://hypothesis.readthedocs.io/) with a minimum of 100 iterations per property.

**`tests/test_properties.py`**:

```python
# Feature: code-necromancer, Property 1: Unused function detection is exhaustive and precise
# Feature: code-necromancer, Property 2: Unused import detection is exhaustive and precise
# Feature: code-necromancer, Property 3: Issue field invariants
# Feature: code-necromancer, Property 4: Summary consistency
# Feature: code-necromancer, Property 5: Burial preserves non-selected code
# Feature: code-necromancer, Property 6: Empty burial is identity
# Feature: code-necromancer, Property 7: Fallback resurrection produces non-empty output for all types
```

**Hypothesis strategy for Python source generation**: Hypothesis's built-in text strategies are not sufficient to reliably produce syntactically valid Python. The property tests use a *composite strategy* that assembles a module from randomly generated:
- Zero to five `import <name>` statements (from a small alphabet of names).
- Zero to three simple function definitions with optional calls to some of the defined functions.
- An optional `return` followed by further statements to exercise unreachable detection.

This keeps generated modules syntactically valid, allowing Hypothesis to effectively explore the analysis logic rather than repeatedly producing `SyntaxError` inputs.

**Integration Tests** (`tests/test_integration.py`):
- Start the Flask test client and issue real HTTP requests.
- Verify HTTP 400 is returned for missing `code` field on `/api/analyze`.
- Verify HTTP 422 is returned for syntactically invalid Python.
- Verify an end-to-end analyze → bury round trip on each Sample Preset produces valid Python output with fewer lines than the input.
- Verify HTTP 400 is returned for missing `snippet` or `type` on `/api/resurrect`.

### Manual / Visual Testing
- Load each Sample Preset in a browser and verify tombstone cards render with correct heights.
- Verify the Halloween theme and typography render correctly on a dark background.
- Verify file upload populates the editor without page reload.
- Verify loading indicators appear and disappear correctly during each backend call.
