"""100-point Importance Scoring Engine matching Section 8 specification."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.collectors.sources import get_publisher_reliability


def compute_importance_score(
    article: dict[str, Any],
    analysis: dict[str, Any],
    *,
    is_duplicate: bool = False,
) -> dict[str, Any]:
    """
    Score importance from 0 to 100:
    - Business relevance: max 25
    - Industry impact: max 20
    - Source credibility: max 15
    - Urgency: max 15
    - Opportunity potential: max 15
    - Novelty: max 10
    """
    text = f"{article.get('title', '')} {article.get('content_summary', '')}".lower()
    category = article.get("category", "")
    rel_level = article.get("relevance_level", "Moderately relevant")
    mentions = article.get("company_mentions") or []
    opps = analysis.get("opportunities") or []

    # 1. Business relevance (max 25) — prioritizes Section 2 core priorities
    rel_base = {"Highly relevant": 19, "Moderately relevant": 13, "Low relevance": 7}.get(rel_level, 8)
    core_bonus = 6 if any(
        t in text
        for t in (
            "bank reconciliation",
            "upi",
            "payment gateway",
            "partial payment",
            "combined payment",
            "invoice matching",
            "invoice ocr",
            "human-in-the-loop",
            "automated bookkeeping",
        )
    ) else (3 if category in {"AI and Accounting Automation", "SME Problems and Market Gaps", "Indian Regulatory Intelligence"} else 0)
    business_relevance = min(25, rel_base + core_bonus)

    # 2. Industry impact (max 20)
    ind_impact = 10
    if category in {"Indian Regulatory Intelligence", "AI and Accounting Automation", "Competitor Intelligence"}:
        ind_impact += 5
    if mentions or any(w in text for w in ("acquisition", "launch", "mandate", "notification", "ai agent", "funding")):
        ind_impact += 5
    industry_impact = min(20, ind_impact)

    # 3. Source credibility (max 15)
    cred = int(article.get("credibility_score") or get_publisher_reliability(article.get("source", ""), default=9))
    source_credibility = max(1, min(15, cred))

    # 4. Urgency (max 15)
    urgency = 5
    try:
        pub_dt = datetime.fromisoformat(str(article.get("published_at", "")).replace("Z", "+00:00"))
        age_h = max(0.0, (datetime.now(timezone.utc) - pub_dt).total_seconds() / 3600.0)
        if age_h <= 4:
            urgency += 6
        elif age_h <= 18:
            urgency += 4
        elif age_h <= 48:
            urgency += 2
    except ValueError:
        urgency += 2
    if any(w in text for w in ("deadline", "effective", "notification", "circular", "launch", "discontinu", "acquisition", "shut")):
        urgency += 4
    urgency = min(15, urgency)

    # 5. Opportunity potential (max 15)
    if opps:
        top_opp_score = max(int(o.get("relevance_score", 70)) for o in opps)
        opp_potential = 15 if top_opp_score >= 85 else 12
    elif category in {"SME Problems and Market Gaps", "Business Opportunity Radar", "Startup and Investment Intelligence"}:
        opp_potential = 11
    elif mentions:
        opp_potential = 8
    else:
        opp_potential = 4

    # 6. Novelty (max 10)
    novelty = 2 if is_duplicate else 9

    total = max(0, min(100, business_relevance + industry_impact + source_credibility + urgency + opp_potential + novelty))
    return {
        "total_score": total,
        "breakdown": {
            "business_relevance": business_relevance,
            "industry_impact": industry_impact,
            "source_credibility": source_credibility,
            "urgency": urgency,
            "opportunity_potential": opp_potential,
            "novelty": novelty,
        },
    }


def classify_alert_tier(
    score: int,
    critical_threshold: int = 80,
    important_threshold: int = 60,
    moderate_threshold: int = 40,
) -> dict[str, str]:
    if score >= critical_threshold:
        return {"tier": "Critical", "action": "send_immediately", "ntfy_priority": "urgent"}
    if score >= important_threshold:
        return {"tier": "Important", "action": "send_immediately", "ntfy_priority": "high"}
    if score >= moderate_threshold:
        return {"tier": "Moderate", "action": "daily_report", "ntfy_priority": "default"}
    return {"tier": "Low", "action": "store_only", "ntfy_priority": "low"}
