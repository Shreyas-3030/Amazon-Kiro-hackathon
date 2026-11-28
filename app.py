"""Code Necromancer: Flask application entry point."""
import os

from flask import Flask

app = Flask(__name__)

# Optional. When unset, the resurrection engine falls back to rule-based output.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

# TODO: GET / -> serve templates/index.html
# TODO: POST /api/analyze
# TODO: POST /api/bury
# TODO: POST /api/resurrect

if __name__ == "__main__":
    app.run(debug=False)
