"""Tests for Gemini AI intelligence, opportunity radar, competitor insights, 100-pt scoring, and quota fallback."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.intelligence.analyzer import AccountingIntelligenceAnalyzer
from app.intelligence.llm_client import ConfigurableLLMClient, LLMQuotaOrAuthError
from app.intelligence.scoring import classify_alert_tier, compute_importance_score


def test_rule_engine_extracts_opportunity_competitor_and_regulatory(test_ctx):
    repo = test_ctx["repo"]
    config = test_ctx["config"]
    analyzer = AccountingIntelligenceAnalyzer(config, repo.store)

    now = datetime.now(timezone.utc).isoformat()
    aid, _ = repo.insert_article(
        {
            "title": "Indian SMEs face UPI and payment gateway partial payment reconciliation bottlenecks despite Zoho Books usage",
            "url": "https://example.com/upi-sme",
            "canonical_url": "https://example.com/upi-sme",
            "source": "Finextra",
            "published_at": now,
            "country": "India",
            "category": "SME Problems and Market Gaps",
            "content_summary": "Businesses using multiple payment gateways struggle with combined payments and marketplace settlements.",
            "company_mentions": ["Zoho Books"],
            "relevance_level": "Highly relevant",
            "credibility_score": 12,
            "content_hash": "h_upi",
        }
    )
    article = {
        "id": aid,
        "title": "Indian SMEs face UPI and payment gateway partial payment reconciliation bottlenecks despite Zoho Books usage",
        "url": "https://example.com/upi-sme",
        "source": "Finextra",
        "published_at": now,
        "country": "India",
        "category": "SME Problems and Market Gaps",
        "content_summary": "Businesses using multiple payment gateways struggle with combined payments and marketplace settlements.",
        "company_mentions": ["Zoho Books"],
        "relevance_level": "Highly relevant",
        "relevance_score": 90,
        "credibility_score": 12,
        "is_duplicate": False,
    }
    res = asyncio.run(analyzer.analyze_article(article))
    assert res["importance_score"] >= 70
    assert len(repo.get_opportunities()) >= 1
    assert len(repo.get_competitor_updates()) >= 1

    # Test regulatory persistence
    reg_id, _ = repo.insert_article(
        {
            "title": "CBIC issues e-invoicing threshold notification effective from 1 April 2027",
            "url": "https://www.cbic.gov.in/notf-12",
            "canonical_url": "https://www.cbic.gov.in/notf-12",
            "source": "CBIC",
            "published_at": now,
            "country": "India",
            "category": "Indian Regulatory Intelligence",
            "content_summary": "Official CBIC notification on e-invoicing compliance.",
            "company_mentions": [],
            "relevance_level": "Highly relevant",
            "credibility_score": 15,
            "content_hash": "h_cbic",
        }
    )
    reg_res = asyncio.run(
        analyzer.analyze_article(
            {
                "id": reg_id,
                "title": "CBIC issues e-invoicing threshold notification effective from 1 April 2027",
                "url": "https://www.cbic.gov.in/notf-12",
                "source": "CBIC",
                "published_at": now,
                "country": "India",
                "category": "Indian Regulatory Intelligence",
                "content_summary": "Official CBIC notification on e-invoicing compliance.",
                "company_mentions": [],
                "relevance_level": "Highly relevant",
                "relevance_score": 95,
                "credibility_score": 15,
                "is_duplicate": False,
            }
        )
    )
    regs = repo.get_regulatory_updates()
    assert len(regs) == 1
    assert regs[0]["verified_status"] == "Official Notification"
    assert regs[0]["effective_date"] == "1 April 2027"
    assert reg_res["importance_score"] >= 75


def test_gemini_quota_exhaustion_falls_back_without_paid_switch(test_ctx, monkeypatch):
    config = test_ctx["config"]
    repo = test_ctx["repo"]
    config.base.gemini_api_key = "fake-gemini-key"
    config.base.openai_api_key = "should-never-be-called"
    config.update({"ai_provider": "gemini"})

    client = ConfigurableLLMClient(config, repo.store)

    async def fake_gemini(*args, **kwargs):
        raise LLMQuotaOrAuthError("Gemini HTTP 429: Resource exhausted", cooldown_minutes=30)

    paid_called = []

    async def fail_if_paid_called(*args, **kwargs):
        paid_called.append(True)
        return {}

    monkeypatch.setattr(client, "_call_gemini", fake_gemini)
    monkeypatch.setattr(client, "_call_openai_compat", fail_if_paid_called)

    out = asyncio.run(client.generate_json("sys", "usr"))
    assert out is None
    assert paid_called == []  # Never silently switches to paid provider!

    quotas = {q["provider"]: q for q in repo.get_api_quota_states()}
    assert quotas["gemini"]["failures_today"] == 1
    assert quotas["gemini"]["quota_exhausted_until"] is not None


def test_100_point_scoring_rubric():
    res = compute_importance_score(
        {
            "title": "New AI bank reconciliation and UPI invoice matching notification",
            "content_summary": "Automated bookkeeping deadline.",
            "category": "AI and Accounting Automation",
            "relevance_level": "Highly relevant",
            "credibility_score": 15,
            "published_at": datetime.now(timezone.utc).isoformat(),
            "company_mentions": ["Zoho Books"],
        },
        {"opportunities": [{"relevance_score": 90}]},
    )
    b = res["breakdown"]
    assert b["business_relevance"] <= 25
    assert b["industry_impact"] <= 20
    assert b["source_credibility"] <= 15
    assert b["urgency"] <= 15
    assert b["opportunity_potential"] <= 15
    assert b["novelty"] <= 10
    assert res["total_score"] >= 80
    assert classify_alert_tier(res["total_score"])["tier"] == "Critical"
