"""Tests for Supabase SQL migration schema, SQLite store parity, and Supabase REST client."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.db.supabase_store import SupabaseRestStore


def test_supabase_sql_migration_defines_all_required_tables_and_rls():
    sql_path = Path(__file__).resolve().parents[1] / "supabase" / "migrations" / "001_initial_schema.sql"
    sql = sql_path.read_text(encoding="utf-8")
    required_tables = [
        "articles",
        "ai_analysis",
        "competitors",
        "competitor_updates",
        "opportunities",
        "regulatory_updates",
        "notifications",
        "reports",
        "source_registry",
        "system_logs",
    ]
    for tbl in required_tables:
        assert f"CREATE TABLE IF NOT EXISTS public.{tbl}" in sql
        assert f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY" in sql

    lockdown_sql = (Path(__file__).resolve().parents[1] / "supabase" / "migrations" / "002_lockdown_auth_rls.sql").read_text(encoding="utf-8")
    assert "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon" in lockdown_sql
    assert "TO authenticated" in lockdown_sql


def test_competitors_and_sources_seeded(test_ctx):
    repo = test_ctx["repo"]
    competitors = repo.get_competitors()
    names = {c["company_name"] for c in competitors}
    assert {
        "Tally", "Zoho Books", "Giddh", "QuickBooks", "Xero", "FreshBooks", "Odoo",
        "Busy Accounting", "Botkeeper", "Pilot", "Bench", "Bookkeeper360", "Zeni",
        "HighRadius", "BlackLine",
    }.issubset(names)

    sources = repo.get_source_registry()
    assert len(sources) >= 15


def test_supabase_rest_store_payload_shape(monkeypatch):
    calls = []

    def fake_req(self, method, table, *, params=None, json_body=None, extra_headers=None):
        calls.append((method, table, params, json_body))
        if method == "GET" and table == "articles":
            return []
        if method == "POST" and table == "articles":
            return [{"id": 42}]
        return [{"id": 1}]

    monkeypatch.setattr(SupabaseRestStore, "_req", fake_req)
    store = SupabaseRestStore("https://demo.supabase.co", "service-role-test")
    aid, created = store.insert_article(
        {
            "title": "UPI Reconciliation Update",
            "url": "https://example.com/upi",
            "canonical_url": "https://example.com/upi",
            "source": "Finextra",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "content_hash": "hash42",
        }
    )
    assert created is True
    assert aid == 42
    assert any(c[0] == "POST" and c[1] == "articles" for c in calls)
