# Requirements Document

## Introduction

Code Necromancer is a Python Flask web application built for the Kiroween 2026 Costume Contest. It presents a haunted graveyard interface where users paste Python source code or upload a `.py` file. A backend static-analysis engine powered by Python's `ast` module scans the code for dead code—unused functions, unused imports, and unreachable statements—and renders each finding as an interactive tombstone card scaled by the number of dead lines. Users can then "Bury Forever" (remove selected dead code and download a clean file) or "Resurrect" (invoke the Gemini AI engine for an explanation and refactored snippet, with a rule-based fallback when no API key is present).

---

## Glossary

- **Analyzer**: The Flask backend component that parses Python source code using the `ast` module and identifies dead-code issues.
- **Dead_Code**: Python source constructs that are never executed or never referenced: unused functions, unused imports, and unreachable statements.
- **Issue**: A single detected Dead_Code occurrence, identified by a unique `id`, `type`, `name`, `start_line`, `end_line`, `line_count`, and `snippet`.
- **Tombstone**: A UI card rendered in the Graveyard that represents one Issue, scaled visually by `line_count`.
- **Graveyard**: The main UI grid of Tombstone cards on the single-page web interface.
- **Resurrection_Engine**: The backend component that generates an explanation and refactored code snippet for a given Issue, using the Gemini API when available or a deterministic rule-based fallback otherwise.
- **Burial_Engine**: The backend component that removes selected Issues from Python source code via AST node removal and returns cleaned source text.
- **Gemini_API**: The Google Generative AI API (`google-genai`) accessed via the `GEMINI_API_KEY` environment variable.
- **Fallback_Engine**: A deterministic, rule-based explainer used by the Resurrection_Engine when `GEMINI_API_KEY` is absent or the Gemini_API call fails.
- **Sample_Preset**: A built-in snippet of Python source code bundled with the UI so judges can populate the editor in one click.
- **Clean_File**: The downloaded `.py` file produced by the Burial_Engine after removing selected Issues.

---

## Requirements

### Requirement 1: Static Code Analysis

**User Story:** As a developer, I want to paste or upload Python code and have the app detect all dead-code issues, so that I can see exactly what is unused or unreachable.

#### Acceptance Criteria

1. WHEN a `POST /api/analyze` request is received with a JSON body containing a `"code"` field, THE Analyzer SHALL parse the Python source using the `ast` module and return a JSON response containing an `"issues"` array and a `"summary"` object.
2. THE Analyzer SHALL detect unused functions defined with `ast.FunctionDef` or `ast.AsyncFunctionDef` that are never called or referenced anywhere in the same module's AST, excluding functions decorated with `@app.route` and dunder methods whose names begin and end with double underscores.
3. THE Analyzer SHALL detect unused imports defined with `ast.Import` or `ast.ImportFrom` whose aliases are never referenced in any subsequent AST node within the same module.
4. THE Analyzer SHALL detect unreachable statements appearing after a `return`, `raise`, `break`, or `continue` statement within the same block.
5. WHEN an Issue is detected, THE Analyzer SHALL include in the Issue object: a unique string `id`, a `type` string (`"unused_function"`, `"unused_import"`, or `"unreachable_code"`), a `name` string, an integer `start_line`, an integer `end_line`, an integer `line_count` equal to `end_line - start_line + 1`, and a `snippet` string containing the relevant source lines.
6. THE Analyzer SHALL include in the `"summary"` object: an integer `total_dead_lines` equal to the sum of all Issue `line_count` values, and an integer `total_issues` equal to the length of the `"issues"` array.
7. IF the `"code"` field is absent from the request body or is not a string, THEN THE Analyzer SHALL return a 400 HTTP status code with a JSON body containing an `"error"` field describing the validation failure.
8. IF the submitted source code contains a syntax error that prevents AST parsing, THEN THE Analyzer SHALL return a 422 HTTP status code with a JSON body containing an `"error"` field that includes the syntax error message.

---

### Requirement 2: Dead-Code Burial

**User Story:** As a developer, I want to select tombstones and click "Bury Forever" so that the selected dead code is cleanly removed and I can download the resulting file.

#### Acceptance Criteria

1. WHEN a `POST /api/bury` request is received with a JSON body containing a `"code"` string and an `"issue_ids"` array, THE Burial_Engine SHALL remove all AST nodes corresponding to the specified `issue_ids` from the source code and return a JSON response containing a `"cleaned_code"` string.
2. THE Burial_Engine SHALL remove only the nodes identified by the supplied `issue_ids` and preserve all other source constructs unchanged.
3. WHEN `"issue_ids"` is an empty array, THE Burial_Engine SHALL return the original source code unchanged in the `"cleaned_code"` field.
4. IF any `issue_id` in the array does not correspond to a detectable Issue in the provided `"code"`, THEN THE Burial_Engine SHALL ignore that `issue_id` and continue processing the remaining valid `issue_ids`.
5. IF the `"code"` field is absent or `"issue_ids"` is absent or not an array, THEN THE Burial_Engine SHALL return a 400 HTTP status code with a JSON body containing an `"error"` field.
6. THE UI SHALL allow the user to trigger a browser download of the `"cleaned_code"` as a `.py` file after a successful bury response.

---

### Requirement 3: AI Resurrection

**User Story:** As a developer, I want to click "Resurrect" on a tombstone and receive an explanation of why the dead code exists and a refactored alternative, so that I can learn from the finding.

#### Acceptance Criteria

1. WHEN a `POST /api/resurrect` request is received with a JSON body containing a `"snippet"` string and a `"type"` string, THE Resurrection_Engine SHALL return a JSON response containing an `"explanation"` string and a `"refactored_code"` string.
2. WHERE `GEMINI_API_KEY` is configured as an environment variable, THE Resurrection_Engine SHALL send the `snippet` and `type` to the Gemini_API and use the response to populate `"explanation"` and `"refactored_code"`.
3. IF `GEMINI_API_KEY` is absent or the Gemini_API call fails, THEN THE Resurrection_Engine SHALL invoke the Fallback_Engine to produce a deterministic explanation and refactored snippet based on the `type` value.
4. THE Fallback_Engine SHALL produce a non-empty `"explanation"` string and a non-empty `"refactored_code"` string for each supported `type` value: `"unused_function"`, `"unused_import"`, and `"unreachable_code"`.
5. IF the `"snippet"` field is absent or the `"type"` field is absent or contains an unrecognized value, THEN THE Resurrection_Engine SHALL return a 400 HTTP status code with a JSON body containing an `"error"` field.

---

### Requirement 4: Haunted Graveyard UI

**User Story:** As a contest judge, I want an immersive Halloween-themed interface that visually represents dead code as tombstones, so that the app is both functional and thematically compelling.

#### Acceptance Criteria

1. THE UI SHALL be served as a single HTML page at `GET /` and SHALL load Tailwind CSS from a CDN with no npm build step required.
2. THE UI SHALL render detected Issues as Tombstone cards in the Graveyard grid, with each Tombstone's visual height or prominence scaled proportionally to its `line_count`.
3. THE UI SHALL apply a dark, Halloween-themed visual design including dark background colors, graveyard-appropriate typography, and thematic iconography.
4. WHEN the user clicks a Tombstone, THE UI SHALL display the Issue's `snippet`, `type`, `name`, `start_line`, and `end_line`.
5. THE UI SHALL provide a "Bury Forever" action on each Tombstone that, when activated, calls `POST /api/bury` with the selected `issue_ids` and triggers a browser download of the Clean_File.
6. THE UI SHALL provide a "Resurrect" action on each Tombstone that, when activated, calls `POST /api/resurrect` with the Issue's `snippet` and `type` and displays the returned `explanation` and `refactored_code` to the user.
7. THE UI SHALL include at least two Sample_Presets that populate the code editor with built-in Python snippets containing known dead-code issues, requiring a single click to load.
8. THE UI SHALL accept `.py` file uploads and populate the code editor with the file's text content without requiring a page reload.
9. WHILE a backend request is in progress, THE UI SHALL display a loading indicator to the user.
10. IF a backend request returns an error response, THEN THE UI SHALL display the `"error"` message to the user without crashing the page.

---

### Requirement 5: Application Configuration and Deployment

**User Story:** As a developer deploying the app, I want the application to run securely and reproducibly, so that judges can run it locally or on a server without exposing secrets.

#### Acceptance Criteria

1. THE Application SHALL read the `GEMINI_API_KEY` value exclusively from an environment variable and SHALL never embed the key in source code or committed files.
2. THE Application SHALL include a `requirements.txt` listing only the packages needed to run: `flask`, `gunicorn`, and `google-genai`.
3. THE Application SHALL be startable with `flask run` for local development and with `gunicorn app:app` for production deployment.
4. THE Application SHALL include a `.gitignore` that excludes `.env` files and `__pycache__` directories from version control.
5. THE Application SHALL keep the `.kiro/` directory tracked in version control.
