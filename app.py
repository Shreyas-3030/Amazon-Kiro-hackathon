"""Code Necromancer: Flask application entry point."""
import os

from flask import Flask, jsonify, render_template, request

import analyzer
import burial
import resurrection

app = Flask(__name__)

# Optional. When unset, the resurrection engine falls back to rule-based output.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")



@app.route("/", methods=["GET"])
def index():
    """Serve the haunted graveyard web interface."""
    return render_template("index.html")


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    """Analyze Python source for dead code."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400
    code = data.get("code")
    if not isinstance(code, str):
        return jsonify({"error": "'code' is required and must be a string."}), 400
    try:
        result = analyzer.analyze(code)
    except SyntaxError as exc:
        return jsonify({"error": f"Syntax error at line {exc.lineno}: {exc.msg}"}), 422
    return jsonify(result), 200


@app.route("/api/bury", methods=["POST"])
def api_bury():
    """Remove selected dead-code issues from Python source."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400
    code = data.get("code")
    if not isinstance(code, str):
        return jsonify({"error": "'code' is required and must be a string."}), 400
    issue_ids = data.get("issue_ids")
    if not isinstance(issue_ids, list):
        return jsonify({"error": "'issue_ids' is required and must be a list."}), 400
    try:
        result = burial.bury(code, issue_ids)
    except SyntaxError as exc:
        return jsonify({"error": f"Syntax error at line {exc.lineno}: {exc.msg}"}), 422
    return jsonify(result), 200


RESURRECT_TYPES = ("unused_function", "unused_import", "unreachable_code")


@app.route("/api/resurrect", methods=["POST"])
def api_resurrect():
    """Generate an explanation and refactored snippet for dead code."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400
    snippet = data.get("snippet")
    if not isinstance(snippet, str):
        return jsonify({"error": "'snippet' is required and must be a string."}), 400
    issue_type = data.get("type")
    if not isinstance(issue_type, str):
        return jsonify({"error": "'type' is required and must be a string."}), 400
    if issue_type not in RESURRECT_TYPES:
        return jsonify({"error": "'type' must be one of: " + ", ".join(RESURRECT_TYPES) + "."}), 400
    result = resurrection.resurrect(snippet, issue_type)
    return jsonify(result), 200


if __name__ == "__main__":
    app.run(debug=False)
