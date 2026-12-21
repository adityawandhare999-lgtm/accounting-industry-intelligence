"""Tests for cleaning, competitor detection, accounting relevance, regulatory verification, and deduplication."""

from __future__ import annotations

from datetime import datetime, timezone

from app.processing.cleaner import clean_article_payload
from app.processing.deduplicator import Deduplicator
from app.processing.relevance import classify_regulatory_status, evaluate_accounting_relevance


def test_cleaning_extracts_competitors_and_strips_tracking():
    raw = {
        "title": "<b>Zoho Books</b> &amp; TallyPrime add automated bank reconciliation",
        "url": "https://example.com/zoho-tally/?utm_source=rss&gclid=xyz",
        "source": "Economic Times",
        "raw_summary": "<p>Indian SMEs gain faster UPI and GST reconciliation.</p>",
        "published_at": datetime.now(timezone.utc).isoformat(),
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }
    cleaned = clean_article_payload(raw)
    assert cleaned["canonical_url"] == "https://example.com/zoho-tally"
    assert "Zoho Books" in cleaned["company_mentions"]
    assert "Tally" in cleaned["company_mentions"]
    assert cleaned["country"] == "India"


def test_accounting_relevance_and_regulatory_classification():
    unrelated = {
        "title": "Premier League weekend football fixtures announced",
        "content_summary": "Match schedule released for Sunday.",
        "source": "Sports News",
        "url": "https://sports.example.com/1",
        "company_mentions": [],
    }
    assert evaluate_accounting_relevance(unrelated)["relevance_level"] == "Irrelevant"

    reconcile = {
        "title": "SMEs struggle with partial payments and UPI gateway reconciliation",
        "content_summary": "Multi-bank and Razorpay settlement matching causes manual bookkeeping delays.",
        "source": "Reddit r/Bookkeeping",
        "url": "https://reddit.com/r/Bookkeeping/1",
        "company_mentions": [],
    }
    rel = evaluate_accounting_relevance(reconcile)
    assert rel["relevance_level"] == "Highly relevant"

    assert classify_regulatory_status("https://www.cbic.gov.in/resources/notf.pdf", "CBIC", "GST notification") == "Official Notification"
    assert classify_regulatory_status("https://news.example.com/gst", "News Paper", "Draft proposal on GST") == "Proposal / Draft"
    assert classify_regulatory_status("https://news.example.com/gst", "News Paper", "GST filing rises") == "News Report / Commentary"


def test_deduplicator_clusters_similar_headlines():
    dedup = Deduplicator()
    existing = [
        {
            "id": 5,
            "title": "Xero launches AI-powered bank reconciliation assistant for small businesses",
            "content_summary": "Automated matching for SME invoices and bank feeds.",
            "canonical_url": "https://a.com/xero",
            "content_hash": "h5",
            "event_cluster_id": "cx5",
        }
    ]
    cand = {
        "title": "Xero introduces AI-powered bank reconciliation assistant for small businesses",
        "content_summary": "Automated matching for SME invoices and bank feeds.",
        "canonical_url": "https://b.com/xero",
        "content_hash": "h6",
    }
    res = dedup.check_duplicate(cand, existing)
    assert res["is_duplicate"] is True
    assert res["duplicate_of_id"] == 5
