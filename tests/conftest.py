"""Pytest fixture configuration."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.collectors.sources import DEFAULT_SOURCES
from app.config import RuntimeConfig, Settings
from app.db.repository import AccountingRepository
from app.db.sqlite_store import SQLiteStore


@pytest.fixture()
def test_ctx(tmp_path):
    db_path = tmp_path / "test_accounting.db"
    settings = Settings(
        storage_backend="sqlite",
        local_sqlite_path=str(db_path),
        ai_provider="rule_based",
        ntfy_topic="",
    )
    config = RuntimeConfig(settings)
    store = SQLiteStore(db_path)
    repo = AccountingRepository(store)
    repo.ensure_seeded(DEFAULT_SOURCES)
    return {"settings": settings, "config": config, "store": store, "repo": repo, "tmp_path": tmp_path}
