"""Pytest configuration — add the project root to sys.path."""

import sys
from pathlib import Path

# Ensure the project root is on the path so that
# `backend.app.*` is importable from test modules.
sys.path.insert(0, str(Path(__file__).parent))
