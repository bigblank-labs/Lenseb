"""Vercel serverless entry point for the Music Analysis API."""

import sys
from pathlib import Path

# Make the project root importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.main import app  # noqa: E402 — must come after sys.path patch

# Vercel expects the ASGI app to be named `app`
__all__ = ["app"]
