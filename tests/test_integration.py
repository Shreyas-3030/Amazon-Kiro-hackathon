"""Integration tests for the Flask API (offline; no GEMINI_API_KEY needed)."""
import ast
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402
import resurrection  # noqa: E402

HTML_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates", "index.html"
)


def load_presets():
    """Extract the PRESETS line arrays from templates/index.html."""
    with open(HTML_PATH, encoding="utf-8") as fh:
        html = fh.read()
    presets = {}
    for key in ("manor", "imports"):
        m = re.search(key + r":\s*\[(.*?)\]\.join\(\"\\n\"\)", html, re.S)
        assert m, f"preset {key} not found in index.html"
        lines = json.loads("[" + m.group(1).rstrip().rstrip(",") + "]")
        presets[key] = "\n".join(lines)
    return presets


PRESETS = load_presets()


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(app_module, "GEMINI_API_KEY", None, raising=False)
    if hasattr(resurrection, "GEMINI_API_KEY"):
        monkeypatch.setattr(resurrection, "GEMINI_API_KEY", None)


@pytest.fixture
def client():
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


# ---- Validation errors ----

def test_analyze_missing_code_returns_400(client):
    assert client.post("/api/analyze", json={}).status_code == 400
    assert client.post("/api/analyze", json={"code": 5}).status_code == 400
    assert client.post("/api/analyze", data="nope").status_code == 400


def test_analyze_invalid_python_returns_422(client):
    resp = client.post("/api/analyze", json={"code": "def broken(:\n    pass"})
    assert resp.status_code == 422
    assert "error" in resp.get_json()


@pytest.mark.parametrize("body", [
    {"type": "unused_function"},
    {"snippet": "x = 1"},
    {},
])
def test_resurrect_missing_fields_returns_400(client, body):
    assert client.post("/api/resurrect", json=body).status_code == 400


@pytest.mark.parametrize("body", [
    {"issue_ids": []},
    {"code": "x = 1\n"},
    {},
])
def test_bury_missing_fields_returns_400(client, body):
    assert client.post("/api/bury", json=body).status_code == 400


# ---- Round trips ----

@pytest.mark.parametrize("name", ["manor", "imports"])
def test_analyze_bury_round_trip_on_presets(client, name):
    code = PRESETS[name]
    resp = client.post("/api/analyze", json={"code": code})
    assert resp.status_code == 200
    issues = resp.get_json()["issues"]
    assert issues

    resp = client.post(
        "/api/bury", json={"code": code, "issue_ids": [i["id"] for i in issues]}
    )
    assert resp.status_code == 200
    cleaned = resp.get_json()["cleaned_code"]
    ast.parse(cleaned)
    assert len(cleaned.splitlines()) < len(code.splitlines())


def test_resurrect_works_offline(client):
    resp = client.post(
        "/api/resurrect", json={"snippet": "import os", "type": "unused_import"}
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["explanation"] and data["refactored_code"] is not None
