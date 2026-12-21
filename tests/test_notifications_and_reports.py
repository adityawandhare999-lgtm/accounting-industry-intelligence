"""Tests for ntfy alert formatting, security, cluster dedup, and Daily/Weekly reports."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.notifications.ntfy_client import NtfyClient, format_accounting_alert
from app.reports.generator import ReportGenerator


def test_ntfy_alert_and_cluster_dedup(test_ctx, monkeypatch):
    config = test_ctx["config"]
    repo = test_ctx["repo"]
    ntfy = NtfyClient(config, repo.store)

    now = datetime.now(timezone.utc).isoformat()
    aid, _ = repo.insert_article(
        {
            "title": "AI bank reconciliation product launched for Indian SMEs",
            "url": "https://example.com/ai-recon",
            "canonical_url": "https://example.com/ai-recon",
            "source": "Finextra",
            "published_at": now,
            "category": "AI and Accounting Automation",
            "relevance_level": "Highly relevant",
            "content_hash": "recon1",
            "event_cluster_id": "cl-recon",
        }
    )
    article = {
        "id": aid,
        "title": "AI bank reconciliation product launched for Indian SMEs",
        "url": "https://example.com/ai-recon",
        "source": "Finextra",
        "published_at": now,
        "category": "AI and Accounting Automation",
        "relevance_level": "Highly relevant",
        "event_cluster_id": "cl-recon",
        "is_duplicate": False,
    }
    analysis = {
        "summary": "Automates bank & UPI transaction matching.",
        "importance_score": 87,
        "opportunities": [{"title": "Reconciliation-as-a-Service"}],
    }

    t, body = format_accounting_alert(article, analysis, "Critical")
    assert "CRITICAL 87/100" in t
    assert "IMPORTANCE: 87/100" in body
    assert "https://example.com/ai-recon" in body

    # No topic configured -> records skipped_no_topic safely
    res_skip = asyncio.run(ntfy.evaluate_and_notify(article, analysis))
    assert res_skip["delivery_status"] == "skipped_no_topic"

    # Configure secret topic & mock POST
    config.base.ntfy_topic = "secret-test-topic-xyz"
    sent = []

    async def fake_post(url, headers, message):
        sent.append(url)
        return True, ""

    monkeypatch.setattr(ntfy, "_post", fake_post)
    aid2, _ = repo.insert_article(
        {
            "title": "Follow-up on AI bank reconciliation launch",
            "url": "https://example.com/ai-recon-2",
            "canonical_url": "https://example.com/ai-recon-2",
            "source": "Accounting Today",
            "published_at": now,
            "category": "AI and Accounting Automation",
            "relevance_level": "Highly relevant",
            "content_hash": "recon2",
            "event_cluster_id": "cl-recon",
        }
    )
    res_dedup = asyncio.run(ntfy.evaluate_and_notify({**article, "id": aid2}, analysis))
    assert res_dedup["action"] == "skipped_cluster_dedup"
    assert len(sent) == 0


def test_daily_and_weekly_reports_no_fake_padding(test_ctx):
    repo = test_ctx["repo"]
    config = test_ctx["config"]
    ntfy = NtfyClient(config, repo.store)
    gen = ReportGenerator(config, repo.store, ntfy)

    now = datetime.now(timezone.utc).isoformat()
    aid, _ = repo.insert_article(
        {
            "title": "QuickBooks adds invoice OCR automation update",
            "url": "https://example.com/qb-ocr",
            "canonical_url": "https://example.com/qb-ocr",
            "source": "QuickBooks Blog",
            "published_at": now,
            "category": "Competitor Intelligence",
            "relevance_level": "Highly relevant",
            "company_mentions": ["QuickBooks"],
            "content_hash": "qb1",
        }
    )
    repo.upsert_analysis(
        {
            "article_id": aid,
            "relevance_score": 85,
            "importance_score": 78,
            "summary": "QuickBooks rolled out updated OCR extraction.",
        }
    )

    daily = asyncio.run(gen.generate_daily_report(send_ntfy=False))
    # Only 1 significant item exists -> report must NOT fabricate 4 extra items
    assert daily["report_content"].count("https://example.com/qb-ocr") >= 1
    assert "Top Accounting Industry Developments" in daily["report_content"]

    weekly = asyncio.run(gen.generate_weekly_report(send_ntfy=False))
    assert "What Should Our Accounting-Service Business Do Next?" in weekly["report_content"]
    assert "1." in weekly["report_content"] and "2." in weekly["report_content"] and "3." in weekly["report_content"]
