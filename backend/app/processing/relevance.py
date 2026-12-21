"""Accounting relevance classification across the 8 monitoring categories & business priorities."""

from __future__ import annotations

import re
from typing import Any

# Core priorities matching Section 2 (Business Context)
CORE_BUSINESS_TERMS = (
    "reconciliation",
    "bank reconciliation",
    "upi",
    "payment gateway",
    "razorpay",
    "cashfree",
    "stripe",
    "invoice matching",
    "invoice-to-payment",
    "partial payment",
    "combined payment",
    "marketplace settlement",
    "settlement reconciliation",
    "invoice ocr",
    "invoice processing",
    "bookkeeping",
    "accounts payable",
    "accounts receivable",
    "human-in-the-loop",
    "multi-bank",
    "automated accounting",
    "ai bookkeeping",
)

GENERAL_ACCOUNTING_TERMS = (
    "accounting",
    "bookkeeper",
    "chartered accountant",
    "cpa",
    "icai",
    "gst",
    "tds",
    "e-invoicing",
    "e-way bill",
    "cbic",
    "mca",
    "income tax",
    "audit",
    "ledger",
    "financial close",
    "financial reporting",
    "inventory valuation",
    "stock valuation",
    "tally",
    "zoho books",
    "giddh",
    "quickbooks",
    "xero",
    "freshbooks",
    "odoo",
    "busy accounting",
    "botkeeper",
    "highradius",
    "blackline",
    "bookkeeper360",
    "bench",
    "pilot",
    "zeni",
)

CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "Indian Regulatory Intelligence",
        ("gst", "cbic", "tds", "income tax", "incometax.gov.in", "mca", "rbi", "icai", "e-invoicing", "e-way bill", "circular", "notification", "gstn"),
    ),
    (
        "AI and Accounting Automation",
        ("ai accounting", "ai bookkeeping", "bookkeeping agent", "automated bank reconciliation", "bank reconciliation", "invoice ocr", "ocr", "payment matching", "accounts payable", "accounts receivable", "ai financial", "fraud detection", "human-in-the-loop", "automation"),
    ),
    (
        "SME Problems and Market Gaps",
        ("struggle", "struggling", "problem", "pain point", "manual bookkeeping", "mismatch", "upi", "payment gateway", "partial payment", "combined payment", "refund adjustment", "marketplace settlement", "cash reconciliation", "cheque", "stock valuation", "complaint", "limitation", "small business", "sme", "msme", "bottleneck"),
    ),
    (
        "Competitor Intelligence",
        ("product update", "new feature", "pricing", "partnership", "acquisition", "launch", "release", "discontinu"),
    ),
    (
        "Startup and Investment Intelligence",
        ("startup", "funding", "series a", "series b", "seed round", "raised", "venture", "fintech", "saas launch", "acquired", "merger"),
    ),
    (
        "Accounting Employment Intelligence",
        ("hiring", "salary", "jobs", "talent shortage", "accountant shortage", "outsourcing", "skill", "career", "layoff", "workforce", "ca demand"),
    ),
    (
        "Business Opportunity Radar",
        ("opportunity", "market gap", "unmet need", "managed bookkeeping", "reconciliation-as-a-service", "advisory"),
    ),
    (
        "Accounting Industry Intelligence",
        ("accounting firm", "virtual firm", "outsourced accounting", "consolidation", "service model", "bookkeeping trend", "practice"),
    ),
]

OFFICIAL_INDIA_DOMAINS = (
    "gst.gov.in",
    "cbic.gov.in",
    "incometax.gov.in",
    "mca.gov.in",
    "rbi.org.in",
    "icai.org",
    "pib.gov.in",
)


def classify_regulatory_status(url: str, source: str, text: str) -> str:
    """Distinguish official government/ICAI notifications from news commentary or proposals."""
    low_url = (url or "").lower()
    low_src = (source or "").lower()
    low_txt = (text or "").lower()
    if any(dom in low_url or dom in low_src for dom in OFFICIAL_INDIA_DOMAINS):
        return "Official Notification"
    if any(w in low_txt for w in ("draft", "proposal", "proposed", "consultation", "may consider", "budget expectation")):
        return "Proposal / Draft"
    return "News Report / Commentary"


def evaluate_accounting_relevance(article: dict[str, Any]) -> dict[str, Any]:
    """Classify relevance level (Highly/Moderately/Low/Irrelevant) and primary category."""
    title = (article.get("title") or "").strip()
    summary = (article.get("content_summary") or "").strip()
    url = (article.get("url") or "").lower()
    source = (article.get("source") or "").lower()
    mentions = article.get("company_mentions") or []
    combined = f"{title} {summary}".lower()

    core_hits = sum(1 for t in CORE_BUSINESS_TERMS if t in combined)
    general_hits = sum(1 for t in GENERAL_ACCOUNTING_TERMS if re.search(rf"\b{re.escape(t)}\b", combined))
    is_official_india = any(d in url or d in source for d in OFFICIAL_INDIA_DOMAINS)

    # Filter generic static portal login/index pages that are not announcements/updates
    low_title = title.lower()
    if any(p in low_title for p in ("login |", "home page,", "e-filing home page", "search hsn / sac")):
        return {
            "relevance_level": "Irrelevant",
            "relevance_score": 5,
            "category": "Irrelevant",
            "reason": "Static portal login/index page without regulatory update or news content.",
        }

    if core_hits == 0 and general_hits == 0 and not mentions and not is_official_india:
        return {
            "relevance_level": "Irrelevant",
            "relevance_score": 10,
            "category": "Irrelevant",
            "reason": "No clear connection to accounting, bookkeeping, reconciliation, competitors, or Indian tax/compliance.",
        }

    # Pick category
    best_category = article.get("category_hint") or "Accounting Industry Intelligence"
    best_hits = 0
    for cat, kws in CATEGORY_RULES:
        hits = sum(1 for kw in kws if kw in combined)
        if hits > best_hits:
            best_hits = hits
            best_category = cat

    # Priority routing for Competitor Intelligence & Official Indian Regulatory
    if is_official_india or (
        any(w in combined for w in ("gst", "cbic", "incometax", "mca", "icai", "rbi", "e-invoicing", "tds"))
        and any(w in combined for w in ("notification", "circular", "rule", "compliance", "due date", "amendment"))
    ):
        best_category = "Indian Regulatory Intelligence"
    elif mentions and best_category in {"Accounting Industry Intelligence", "Competitor Intelligence"}:
        best_category = "Competitor Intelligence"

    # Compute deterministic relevance score (0-100) and 4-tier classification
    raw_score = 35 + core_hits * 18 + general_hits * 10 + (15 if mentions else 0) + (20 if is_official_india else 0)
    score = max(0, min(100, raw_score))

    if core_hits >= 1 or (general_hits >= 2 and (mentions or is_official_india)) or score >= 75:
        level = "Highly relevant"
    elif score >= 45:
        level = "Moderately relevant"
    else:
        level = "Low relevance"

    return {
        "relevance_level": level,
        "relevance_score": score,
        "category": best_category,
        "reason": f"core_hits={core_hits}, general_hits={general_hits}, competitors={len(mentions)}, official_india={is_official_india}",
    }
