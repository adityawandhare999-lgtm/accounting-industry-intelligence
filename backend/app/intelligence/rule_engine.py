"""Deterministic accounting industry research, competitor, opportunity, and regulatory fallback engine."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from app.processing.relevance import OFFICIAL_INDIA_DOMAINS, classify_regulatory_status

OPPORTUNITY_PATTERNS: list[dict[str, Any]] = [
    {
        "key": "upi_gateway_reconciliation",
        "triggers": ("upi", "payment gateway", "razorpay", "cashfree", "stripe", "payout", "settlement", "marketplace settlement"),
        "title": "Unified UPI, Payment Gateway & Marketplace Reconciliation-as-a-Service",
        "problem": "SMEs using multiple payment gateways, UPI handles, and marketplace payouts struggle with mismatched settlement batches, gateway fees, refunds, and timing gaps.",
        "target_customer": "Indian D2C brands, e-commerce sellers, multi-channel retail SMEs",
        "existing_alternatives": "Manual Excel VLOOKUPs, basic bank feeds in Tally/Zoho Books",
        "potential_solution": "Automated ingestion of bank statements, Razorpay/Cashfree/UPI settlement reports, and invoice ledgers with human-in-the-loop exception sign-off.",
        "required_technology": "Gateway settlement parsers, fuzzy/combined amount-matching rules, accounting API connectors (Tally/Zoho/Odoo)",
        "operational_difficulty": "Medium",
        "competition_level": "Medium",
        "feasibility": "High",
        "score": 90,
    },
    {
        "key": "partial_combined_invoice_matching",
        "triggers": ("partial payment", "combined payment", "invoice matching", "invoice-to-payment", "accounts receivable", "bank reconciliation", "multi-bank"),
        "title": "AI-Assisted Partial, Combined & Multi-Bank Invoice Reconciliation Service",
        "problem": "B2B clients frequently pay multiple invoices in one lump sum or remit partial amounts after TDS/deductions, breaking standard 1-to-1 bank matching rules.",
        "target_customer": "B2B distributors, service agencies, manufacturers with multi-bank accounts",
        "existing_alternatives": "Manual ledger scrutiny by junior accountants and spreadsheet tracking",
        "potential_solution": "Subset-sum and TDS-aware invoice-to-payment matching engine backed by qualified human bookkeeper review.",
        "required_technology": "Bank statement parser, subset-sum/LLM matching heuristics, human verification queue",
        "operational_difficulty": "Medium",
        "competition_level": "Low-Medium",
        "feasibility": "High",
        "score": 88,
    },
    {
        "key": "automated_invoice_ocr_hitl",
        "triggers": ("invoice ocr", "invoice processing", "manual bookkeeping", "accounts payable", "data entry", "paper invoice"),
        "title": "Automated Invoice Processing & Human-Verified Bookkeeping Workflow",
        "problem": "Small businesses waste hours manually keying supplier bills, GSTIN fields, and line items while risking input errors.",
        "target_customer": "Growing SMEs with high monthly vendor bill volume",
        "existing_alternatives": "Manual data entry or standalone OCR tools without ledger validation",
        "potential_solution": "OCR extraction pipeline connected directly to Tally/Zoho/QuickBooks with mandatory human-in-the-loop approval before posting.",
        "required_technology": "Document OCR/LLM extraction, GSTIN & HSN validation, accounting sync",
        "operational_difficulty": "Low-Medium",
        "competition_level": "Medium-High",
        "feasibility": "High",
        "score": 82,
    },
    {
        "key": "gst_einvoice_compliance_bookkeeping",
        "triggers": ("gst", "e-invoicing", "e-way bill", "tds", "cbic", "gstn", "itc mismatch", "2b reconciliation"),
        "title": "Continuous GST / TDS Reconciliation & Managed SME Compliance Retainer",
        "problem": "Frequent GST/e-invoicing/TDS changes create GSTR-2B input tax credit mismatches and compliance penalties for small firms.",
        "target_customer": "Indian MSMEs above e-invoicing and GST audit thresholds",
        "existing_alternatives": "End-of-month CA panic reconciliations via disconnected spreadsheets",
        "potential_solution": "Weekly automated purchase-register vs GSTR-2B matching with proactive vendor follow-up and CA/partner oversight.",
        "required_technology": "GST/e-invoice parser, automated variance alerts, client exception dashboard",
        "operational_difficulty": "Medium",
        "competition_level": "Medium",
        "feasibility": "High",
        "score": 84,
    },
    {
        "key": "sme_financial_visibility_reporting",
        "triggers": ("cash flow", "financial visibility", "monthly close", "financial reporting", "inventory valuation", "stock valuation"),
        "title": "Automated Monthly Close, Cash-Flow & Stock Analytics Service for SMEs",
        "problem": "Owners lack timely monthly P&L, cash-flow visibility, and accurate inventory valuation due to delayed manual bookkeeping.",
        "target_customer": "Funded startups, trading firms, and multi-location SMEs",
        "existing_alternatives": "Delayed quarterly/annual compliance-only accounting",
        "potential_solution": "Standardized monthly close workflow combining automated reconciliations with partner-reviewed MIS & cash dashboards.",
        "required_technology": "Accounting API pipelines, automated MIS templates, anomaly checks",
        "operational_difficulty": "Medium",
        "competition_level": "Medium",
        "feasibility": "High",
        "score": 80,
    },
]


class RuleBasedIntelligenceEngine:
    """Provides structured 6-question summaries, competitor updates, opportunities, and regulatory tags."""

    def analyze(self, article: dict[str, Any]) -> dict[str, Any]:
        title = article.get("title", "")
        summary_raw = article.get("content_summary", "") or title
        source = article.get("source", "Unknown")
        country = article.get("country", "Global")
        category = article.get("category", "Accounting Industry Intelligence")
        mentions = article.get("company_mentions") or []
        url = article.get("url", "")
        text = f"{title} {summary_raw}".lower()

        who = ", ".join(mentions) if mentions else f"Industry participants / authorities ({source}, {country})"
        what = title.rstrip(".") + "."
        where = country
        why_important = (
            f"Classified under {category}; reflects evolving tooling, competitive dynamics, SME pain points, "
            f"or compliance obligations in global/Indian accounting."
        )

        # Business meaning tailored to Section 2 (reconciliation, UPI, automation + human-in-the-loop)
        if any(t in text for t in ("reconciliation", "upi", "payment gateway", "partial payment", "combined payment", "marketplace")):
            our_meaning = (
                "Directly relevant to our planned reconciliation-first bookkeeping model (multi-bank, UPI, payment gateways, "
                "partial/combined invoice matching) paired with human-in-the-loop verification."
            )
            industry_effect = "Signals rising demand and tooling investment around complex payment-to-invoice reconciliation workflows."
        elif any(t in text for t in ("ai", "automation", "ocr", "agent")):
            our_meaning = (
                "Highlights automation workflows we can adopt internally to lower repetitive manual effort while retaining "
                "human review and professional oversight as our quality differentiator."
            )
            industry_effect = "Routine bookkeeping and data entry are increasingly automated, shifting firm value toward exception handling and advisory."
        elif category == "Indian Regulatory Intelligence":
            our_meaning = (
                "Impacts Indian SME compliance workflows; verify official text directly before modifying client accounting procedures."
            )
            industry_effect = "Updates compliance scope for Indian accounting teams, tax filings, and software workflows."
        elif mentions:
            our_meaning = (
                f"Tracks product or strategic movement by {', '.join(mentions)}; study whether this creates a partnership tool or competitive gap."
            )
            industry_effect = "Shifts feature benchmarks and expectations among SME accounting buyers."
        else:
            our_meaning = "Provides directional context on accounting service models, talent trends, or SME demand."
            industry_effect = "Contributes to ongoing evolution in tech-enabled bookkeeping and accounting services."

        summary = (
            f"What happened: {what} Who: {who}. Where: {where}. "
            f"Why it matters: {why_important} Business implication: {our_meaning}"
        )

        is_official = any(d in url.lower() or d in source.lower() for d in OFFICIAL_INDIA_DOMAINS)
        confidence = 82 if is_official else (72 if mentions or int(article.get("credibility_score", 9)) >= 12 else 58)
        facts_vs_inf = (
            f"Fact: Reported by {source} ({'Official source' if is_official else 'Industry/news source'}) on {article.get('published_at', '')[:10]}. "
            f"Inference: Strategic impact assessed via deterministic domain rules pending LLM verification."
        )

        opportunities = self._detect_opportunities(article, text)
        comp_updates = self._build_competitor_updates(article, text)
        reg_update = self._build_regulatory_update(article, text)

        return {
            "summary": summary,
            "key_development": what,
            "business_impact": our_meaning,
            "confidence": confidence,
            "evidence": f"{source} ({url})",
            "what_happened": what,
            "who_involved": who,
            "where_happened": where,
            "why_important": why_important,
            "industry_effect": industry_effect,
            "our_business_meaning": our_meaning,
            "facts_vs_inference": facts_vs_inf,
            "opportunities": opportunities,
            "competitor_updates": comp_updates,
            "regulatory_update": reg_update,
        }

    def _detect_opportunities(self, article: dict[str, Any], text: str) -> list[dict[str, Any]]:
        detected: list[dict[str, Any]] = []
        for pat in OPPORTUNITY_PATTERNS:
            hits = [t for t in pat["triggers"] if t in text]
            if not hits:
                continue
            dedup_key = hashlib.md5(pat["key"].encode("utf-8")).hexdigest()[:16]
            detected.append(
                {
                    "title": pat["title"],
                    "problem": pat["problem"],
                    "target_customer": pat["target_customer"],
                    "existing_alternatives": pat["existing_alternatives"],
                    "demand_evidence": f"Evidence signal ({', '.join(hits)}) observed in '{article['title']}' ({article['source']}).",
                    "potential_solution": pat["potential_solution"],
                    "required_technology": pat["required_technology"],
                    "operational_difficulty": pat["operational_difficulty"],
                    "competition_level": pat["competition_level"],
                    "feasibility": pat["feasibility"],
                    "relevance_score": pat["score"],
                    "source_articles": [{"title": article["title"], "url": article["url"], "source": article["source"]}],
                    "dedup_key": dedup_key,
                }
            )
        return detected

    def _build_competitor_updates(self, article: dict[str, Any], text: str) -> list[dict[str, Any]]:
        mentions = article.get("company_mentions") or []
        if not mentions:
            return []
        update_type = "Product Update"
        if any(w in text for w in ("pricing", "plan", "subscription", "fee", "cost")):
            update_type = "Pricing Update"
        elif any(w in text for w in ("partner", "integration", "integrates")):
            update_type = "Partnership / Integration"
        elif any(w in text for w in ("acquir", "merger", "bought")):
            update_type = "Acquisition"
        elif any(w in text for w in ("shut", "discontinu", "sunset", "clos")):
            update_type = "Discontinuation / Risk"
        elif any(w in text for w in ("ai", "agent", "automat")):
            update_type = "AI Feature Launch"
        elif any(w in text for w in ("complaint", "bug", "issue", "fail", "slow", "frustrat")):
            update_type = "Customer Limitation / Complaint"

        out = []
        for comp_name in mentions:
            out.append(
                {
                    "company_name": comp_name,
                    "update_type": update_type,
                    "description": article["title"],
                    "what_changed": article.get("content_summary", "")[:350] or article["title"],
                    "why_introduced": "Inferred from public release/news coverage; verify full release notes at source URL.",
                    "benefiting_customers": "SMEs, bookkeepers, or finance teams within the product's target segment.",
                    "competitive_advantage": f"Enhances {comp_name}'s positioning in {update_type.lower()}.",
                    "service_impact": "Evaluate compatibility or service gap relative to our reconciliation-led offering.",
                    "differentiation_opportunity": "Differentiate with human-in-the-loop accountability, Indian UPI/gateway depth, and multi-system reconciliation.",
                    "source_url": article["url"],
                }
            )
        return out

    def _build_regulatory_update(self, article: dict[str, Any], text: str) -> dict[str, Any] | None:
        if article.get("category") != "Indian Regulatory Intelligence":
            return None
        url = article.get("url", "")
        source = article.get("source", "")
        authority = "Indian Regulatory Authority"
        for auth, terms in (
            ("GST / GSTN", ("gst.gov.in", "gstn", "gst council", "gstr")),
            ("CBIC", ("cbic", "customs", "central board of indirect")),
            ("Income Tax India", ("incometax", "cbdt", "tds", "income tax")),
            ("MCA", ("mca.gov.in", "ministry of corporate affairs", "roc")),
            ("RBI", ("rbi.org.in", "reserve bank of india", "rbi")),
            ("ICAI", ("icai.org", "icai", "institute of chartered accountants")),
        ):
            if any(t in text or t in url.lower() or t in source.lower() for t in terms):
                authority = auth
                break

        status = classify_regulatory_status(url, source, text)
        orig_text = f"{article.get('title', '')} {article.get('content_summary', '')}"
        eff_match = re.search(
            r"effective\s+(?:from\s+)?([0-9]{1,2}\s+[A-Za-z]+\s+20[0-9]{2}|20[0-9]{2}-[0-9]{2}-[0-9]{2})",
            orig_text,
            re.IGNORECASE,
        )
        effective_date = eff_match.group(1) if eff_match else "Not specified"

        area = "General Compliance"
        if "gst" in text or "e-invoic" in text or "e-way" in text:
            area = "GST, E-Invoicing & Indirect Tax"
        elif "tds" in text or "income tax" in text:
            area = "Direct Tax & TDS Compliance"
        elif "mca" in text or "company" in text:
            area = "Corporate & MCA Filings"
        elif "rbi" in text or "upi" in text or "payment" in text:
            area = "Banking, UPI & Payment Regulation"
        elif "icai" in text or "audit" in text:
            area = "Accounting & Auditing Standards"

        return {
            "authority": authority,
            "title": article["title"],
            "announcement_date": str(article.get("published_at", ""))[:10],
            "effective_date": effective_date,
            "category": "Indian Regulatory Intelligence",
            "official_url": url,
            "verified_status": status,
            "affected_business_area": area,
            "ai_explanation": (
                f"[{status}] Summary from {source}: {article.get('content_summary', '')[:320]} "
                f"(Note: Always consult the linked official source before applying tax or legal interpretations.)"
            ),
        }
