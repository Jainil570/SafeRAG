"""
Shared test configuration for security tests.
"""

import sys
from pathlib import Path

# Add backend to path so tests can import app modules
backend_dir = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

import pytest
from app.config import Settings


@pytest.fixture
def test_settings() -> Settings:
    """Provide test settings with isolated paths."""
    return Settings(
        upload_dir=Path("test_uploads"),
        chroma_persist_dir=Path("test_chroma"),
        log_dir=Path("test_logs"),
    )
