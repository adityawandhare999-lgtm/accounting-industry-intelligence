"""End-to-end tests for CloudJobRunner and FastAPI API endpoints."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.jobs.runner import CloudJobRunner
from app.main import create_app


def test_cloud_runner_and_fastapi_e2e(test_ctx, monkeypatch):
    repo = test_ctx["repo"]
    config = test_ctx["config"]
    runner = CloudJobRunner(repo, config)

    now = datetime.now(timezone.utc).isoformat()

    async def fake_collect_sources(sources):
        return [
            {
                "source_name": "Accounting Today",
                "source_type": "industry_rss",
                "success": True,
                "error": "",
                "items": [
                    {
                        "title": "Indian SMEs seek automated UPI and multi-bank reconciliation workflows",
                        "url": "https://example.com/upi-multi-bank?utm_source=test",
                        "source": "Accounting Today",
                        "source_type": "industry_rss",
                        "published_at": now,
                        "collected_at": now,
                        "country_hint": "India",
                        "category_hint": "SME Problems and Market Gaps",
                        "raw_summary": "Partial payments and gateway fees complicate manual bookkeeping.",
                        "credibility_score": 13,
                    }
                ],
            }
        ]

    async def fake_gdelt(mode_key="industry"):
        return {"source_name": "GDELT", "source_type": "gdelt", "success": True, "items": [], "error": ""}

    monkeypatch.setattr(runner.rss, "collect_sources", fake_collect_sources)
    monkeypatch.setattr(runner.gdelt, "collect_mode", fake_gdelt)

    stats = asyncio.run(runner.run_collection_job("industry", force_poll=True))
    assert stats["relevant_stored"] == 1
    assert stats["articles_analyzed"] == 1
    assert stats["alerts_triggered"] == 1

    # Now test FastAPI over the same populated SQLite DB
    app = create_app(sqlite_path=test_ctx["tmp_path"] / "test_accounting.db")
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        ov = client.get("/api/overview").json()
        assert ov["totals"]["articles_monitored"] == 1
        assert ov["totals"]["opportunities_detected"] >= 1

        opps = client.get("/api/opportunities").json()["items"]
        oid = opps[0]["id"]
        bm = client.patch(f"/api/opportunities/{oid}/bookmark", json={"is_bookmarked": True}).json()
        assert bm["opportunity"]["is_bookmarked"] is True

        sme = client.get("/api/sme-problems").json()["clusters"]
        assert any(c["frequency"] >= 1 for c in sme)

        rep = client.post("/api/reports/generate", json={"report_type": "daily", "send_ntfy": False})
        assert rep.status_code == 200
        assert "UPI" in rep.json()["report"]["report_content"]

        upd = client.put("/api/settings", json={"alert_critical_threshold": 85, "geographic_scope": "India"}).json()
        assert upd["settings"]["alert_critical_threshold"] == 85
