"""Workflow tests use a synthetic principal; auth tests exercise the real guard."""

import os
from collections.abc import Iterator

import pytest

# Synthetic provider configuration, never credentials for a real project.
os.environ.setdefault("SUPABASE_URL", "https://synthetic.example.invalid")
os.environ.setdefault("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_synthetic_test_only")
os.environ.setdefault("REVVIEW_DEMO_USER_ID", "Synthetic Author")

from app.identity import Identity, require_authentication, require_demo_user
from app.main import app


@pytest.fixture(autouse=True)
def synthetic_principal() -> Iterator[None]:
    """Install shared demo identity overrides for a test and remove them afterward."""
    app.dependency_overrides[require_authentication] = lambda: None
    app.dependency_overrides[require_demo_user] = lambda: Identity("Synthetic Author")
    yield
    app.dependency_overrides.pop(require_authentication, None)
    app.dependency_overrides.pop(require_demo_user, None)
