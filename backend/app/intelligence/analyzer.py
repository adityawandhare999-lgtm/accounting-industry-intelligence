"""Intelligence orchestrator unifying Gemini LLM analysis, rule fallback, competitors, opportunities, and regulatory records."""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from app.config import RuntimeConfig
from app.intelligence.llm_client import ConfigurableLLMClient
from app.intelligence.rule_engine import RuleBasedIntelligenceEngine
from app.intelligence.scoring import compute_importance_score
from app.processing.relevance import classify_regulatory_status

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the head of strategy and research for an upcoming technology-enabled SME accounting and bookkeeping firm in India.
Our core focus areas: SME bookkeeping, multi-bank reconciliation, UPI & payment gateway reconciliation, partial/combined invoice-to-payment matching, marketplace settlements, automated invoice OCR, AI workflows with human-in-the-loop verification, and Indian GST/TDS/MCA/RBI/ICAI compliance.

STRICT RULES:
1. Never invent competitor features, pricing, market sizes, revenue projections, or customer numbers.
2. Clearly distinguish verified facts from AI interpretations/hypotheses.
3. For regulatory items, distinguish official notifications from commentary and NEVER offer unverified legal/tax advice.
4. Return ONLY valid JSON matching the schema below.

JSON Schema:
{
  "what_happened": "Concise factual statement",
  "who_involved": "Companies, authorities, or segments involved",
  "where_happened": "Country or region",
  "why_important": "Why this matters for accounting/bookkeeping",
  "industry_effect": "Effect on the wider accounting industry",
  "our_business_meaning": "Specific relevance to our reconciliation + AI + human-in-the-loop accounting business",
  "summary": "Clear plain-English 3-4 sentence synthesis answering all 6 questions",
  "confidence": 0-100 integer,
  "facts_vs_inference": "Explicitly separate confirmed facts from AI interpretation",
  "competitor_insights": [
    {
      "company_name": "Exact matched competitor name if applicable",
      "update_type": "Product Update | Pricing Update | AI Feature Launch | Partnership | Acquisition | Customer Complaint | Discontinuation",
      "what_changed": "Verified change only",
      "why_introduced": "Strategic rationale",
      "benefiting_customers": "Customer segment",
      "competitive_advantage": "Advantage created",
      "service_impact": "Impact on our planned services",
      "differentiation_opportunity": "How we can differentiate"
    }
  ],
  "opportunity": {
    "detected": true/false,
    "title": "Short opportunity title",
    "problem": "Specific SME/market pain point",
    "target_customer": "Target SME segment",
    "existing_alternatives": "Current manual or software alternatives",
    "demand_evidence": "Grounded evidence strictly from this article",
    "potential_solution": "Service + automation workflow we could offer",
    "required_technology": "Tech components needed",
    "operational_difficulty": "Low | Medium | High",
    "competition_level": "Low | Medium | High",
    "feasibility": "Low | Medium | High",
    "relevance_score": 0-100 integer
  }
}"""


class AccountingIntelligenceAnalyzer:
    """Runs Gemini AI (when within free quota) or deterministic rule fallback and updates intelligence tables."""

    def __init__(self, config: RuntimeConfig, store: Any) -> None:
        self.config = config
        self.store = store
        self.llm = ConfigurableLLMClient(config, store)
        self.rule_engine = RuleBasedIntelligenceEngine()
        self._comp_map_cache: dict[str, int] | None = None

    def _get_comp_map(self) -> dict[str, int]:
        if self._comp_map_cache is None:
            self._comp_map_cache = {c["company_name"].lower(): c["id"] for c in self.store.get_competitors()}
        return self._comp_map_cache

    async def analyze_article(self, article: dict[str, Any]) -> dict[str, Any]:
        fallback = self.rule_engine.analyze(article)
        mode = "rule_based"
        provider = "rule_based"
        model = "deterministic-v1"
        queued_for_llm = False

        # Send High/Moderate relevance or Competitor/Regulatory items to Gemini API when available
        should_call_llm = (
            str(self.config.get("ai_provider") or "gemini").lower() != "rule_based"
            and article.get("relevance_level") in {"Highly relevant", "Moderately relevant"}
        )

        merged = dict(fallback)
        if should_call_llm:
            user_prompt = (
                f"TITLE: {article['title']}\n"
                f"SOURCE: {article['source']} (URL: {article['url']})\n"
                f"PUBLISHED: {article['published_at']}\n"
                f"COUNTRY: {article['country']}\n"
                f"CATEGORY: {article['category']}\n"
                f"COMPETITORS MENTIONED: {', '.join(article.get('company_mentions') or []) or 'None'}\n"
                f"EXCERPT: {article.get('content_summary', '')}"
            )
            llm_resp = await self.llm.generate_json(SYSTEM_PROMPT, user_prompt)
            if llm_resp is not None:
                raw, provider, model = llm_resp
                mode = "llm"
                merged = self._merge_llm(raw, fallback, article)
            else:
                # Queue for later LLM upgrade if free quota was exhausted or unconfigured
                queued_for_llm = True

        score_res = compute_importance_score(article, merged, is_duplicate=bool(article.get("is_duplicate")))

        analysis_row = {
            "article_id": article["id"],
            "relevance_score": int(article.get("relevance_score") or 70),
            "importance_score": score_res["total_score"],
            "summary": merged["summary"],
            "key_development": merged["key_development"],
            "business_impact": merged["business_impact"],
            "confidence": int(merged["confidence"]),
            "evidence": merged["evidence"],
            "what_happened": merged["what_happened"],
            "who_involved": merged["who_involved"],
            "where_happened": merged["where_happened"],
            "why_important": merged["why_important"],
            "industry_effect": merged["industry_effect"],
            "our_business_meaning": merged["our_business_meaning"],
            "facts_vs_inference": merged["facts_vs_inference"],
            "score_breakdown": score_res["breakdown"],
            "analysis_mode": mode,
            "provider": provider,
            "model": model,
            "is_queued_for_llm": queued_for_llm,
        }
        self.store.upsert_analysis(analysis_row)

        # Persist Competitor Updates
        if merged.get("competitor_updates"):
            comp_map = self._get_comp_map()
            for cu in merged["competitor_updates"]:
                cid = comp_map.get(str(cu.get("company_name", "")).lower())
                if cid:
                    self.store.upsert_competitor_update(
                        {
                            "competitor_id": cid,
                            "article_id": article["id"],
                            "update_type": cu.get("update_type", "Product Update"),
                            "description": cu.get("description", article["title"]),
                            "what_changed": cu.get("what_changed", ""),
                            "why_introduced": cu.get("why_introduced", ""),
                            "benefiting_customers": cu.get("benefiting_customers", ""),
                            "competitive_advantage": cu.get("competitive_advantage", ""),
                            "service_impact": cu.get("service_impact", ""),
                            "differentiation_opportunity": cu.get("differentiation_opportunity", ""),
                            "source_url": article["url"],
                        }
                    )

        # Persist Business Opportunities
        for opp in merged.get("opportunities") or []:
            self.store.upsert_opportunity(opp)

        # Persist Indian Regulatory Updates
        reg = merged.get("regulatory_update")
        if reg:
            reg["article_id"] = article["id"]
            self.store.upsert_regulatory_update(reg)

        return {**analysis_row, "opportunities": merged.get("opportunities", [])}

    @staticmethod
    def _merge_llm(raw: dict[str, Any], fallback: dict[str, Any], article: dict[str, Any]) -> dict[str, Any]:
        out = dict(fallback)
        for k in (
            "summary",
            "what_happened",
            "who_involved",
            "where_happened",
            "why_important",
            "industry_effect",
            "our_business_meaning",
            "facts_vs_inference",
        ):
            if raw.get(k):
                out[k] = str(raw[k]).strip()

        out["key_development"] = out["what_happened"]
        out["business_impact"] = out["our_business_meaning"]
        try:
            out["confidence"] = max(0, min(100, int(raw.get("confidence", fallback["confidence"]))))
        except (TypeError, ValueError):
            pass

        # Competitor insights from LLM
        comp_insights = raw.get("competitor_insights")
        if isinstance(comp_insights, list) and comp_insights:
            valid_mentions = {m.lower() for m in (article.get("company_mentions") or [])}
            parsed_comp = []
            for ci in comp_insights:
                cname = str(ci.get("company_name", "")).strip()
                if cname.lower() in valid_mentions:
                    parsed_comp.append(
                        {
                            "company_name": cname,
                            "update_type": str(ci.get("update_type", "Product Update")),
                            "description": article["title"],
                            "what_changed": str(ci.get("what_changed", "")),
                            "why_introduced": str(ci.get("why_introduced", "")),
                            "benefiting_customers": str(ci.get("benefiting_customers", "")),
                            "competitive_advantage": str(ci.get("competitive_advantage", "")),
                            "service_impact": str(ci.get("service_impact", "")),
                            "differentiation_opportunity": str(ci.get("differentiation_opportunity", "")),
                            "source_url": article["url"],
                        }
                    )
            if parsed_comp:
                out["competitor_updates"] = parsed_comp

        # Opportunity from LLM
        opp = raw.get("opportunity")
        if isinstance(opp, dict) and opp.get("detected") and opp.get("title") and opp.get("problem"):
            dedup_key = hashlib.md5(str(opp["title"]).lower().strip().encode("utf-8")).hexdigest()[:16]
            try:
                rel_score = max(0, min(100, int(opp.get("relevance_score", 75))))
            except (TypeError, ValueError):
                rel_score = 75
            out["opportunities"] = [
                {
                    "title": str(opp["title"]).strip(),
                    "problem": str(opp["problem"]).strip(),
                    "target_customer": str(opp.get("target_customer", "SMEs")).strip(),
                    "existing_alternatives": str(opp.get("existing_alternatives", "")).strip(),
                    "demand_evidence": str(opp.get("demand_evidence", article["title"])).strip(),
                    "potential_solution": str(opp.get("potential_solution", "")).strip(),
                    "required_technology": str(opp.get("required_technology", "")).strip(),
                    "operational_difficulty": str(opp.get("operational_difficulty", "Medium")).strip(),
                    "competition_level": str(opp.get("competition_level", "Medium")).strip(),
                    "feasibility": str(opp.get("feasibility", "Medium")).strip(),
                    "relevance_score": rel_score,
                    "source_articles": [{"title": article["title"], "url": article["url"], "source": article["source"]}],
                    "dedup_key": dedup_key,
                }
            ]

        # Keep regulatory official status grounded
        if out.get("regulatory_update"):
            out["regulatory_update"]["ai_explanation"] = (
                f"[{classify_regulatory_status(article['url'], article['source'], article['title'])}] "
                f"{out['summary']} (Verify official text before applying tax/compliance interpretations.)"
            )

        return out
