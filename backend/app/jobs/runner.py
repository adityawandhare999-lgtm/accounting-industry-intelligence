"""Orchestrates Workflows A-E cleanly inside ephemeral cloud runners (GitHub Actions)."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from app.collectors.gdelt_collector import GDELTCollector
from app.collectors.rss_collector import RSSCollector
from app.collectors.sources import DEFAULT_SOURCES
from app.config import RuntimeConfig
from app.db.repository import AccountingRepository
from app.intelligence.analyzer import AccountingIntelligenceAnalyzer
from app.notifications.ntfy_client import NtfyClient
from app.processing.cleaner import clean_article_payload
from app.processing.deduplicator import Deduplicator
from app.processing.relevance import evaluate_accounting_relevance
from app.reports.generator import ReportGenerator

logger = logging.getLogger(__name__)


class CloudJobRunner:
    """Stateless per-run cloud orchestrator designed for GitHub Actions + Supabase."""

    def __init__(self, repo: AccountingRepository, config: RuntimeConfig) -> None:
        self.repo = repo
        self.config = config
        self.rss = RSSCollector()
        self.gdelt = GDELTCollector()
        self.deduplicator = Deduplicator()
        self.analyzer = AccountingIntelligenceAnalyzer(config, repo.store)
        self.ntfy = NtfyClient(config, repo.store)
        self.reports = ReportGenerator(config, repo.store, self.ntfy)

    async def run_collection_job(
        self,
        job_mode: str = "industry",
        *,
        force_poll: bool = False,
        max_analyze: int = 20,
    ) -> dict[str, Any]:
        """
        Execute Workflow A (industry), B (competitor), C (regulatory), or all.
        Uses incremental polling intervals from source_registry to conserve GitHub Actions & API quotas.
        """
        self.repo.ensure_seeded(DEFAULT_SOURCES)

        source_type_map = {
            "industry": "industry_rss",
            "competitor": "competitor_rss",
            "regulatory": "regulatory_rss",
            "all": None,
        }
        if job_mode not in source_type_map:
            raise ValueError(f"Unsupported collection mode: {job_mode}")

        due_sources = self.repo.get_sources_due_for_polling(
            source_type=source_type_map[job_mode],
            force=force_poll,
        )

        rss_results = await self.rss.collect_sources(due_sources)
        gdelt_keys = ["industry", "competitor", "regulatory"] if job_mode == "all" else [job_mode]
        gdelt_results = []
        for idx, k in enumerate(gdelt_keys):
            if idx > 0:
                await asyncio.sleep(5.2)  # Respect GDELT 1 req / 5s rate limit
            gdelt_results.append(await self.gdelt.collect_mode(k))

        stats: dict[str, Any] = {
            "job_mode": job_mode,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "sources_polled": len(due_sources),
            "raw_fetched": 0,
            "relevant_stored": 0,
            "duplicates_filtered": 0,
            "irrelevant_filtered": 0,
            "articles_analyzed": 0,
            "alerts_triggered": 0,
            "alerts_sent": 0,
            "retries_succeeded": 0,
        }

        raw_items: list[dict[str, Any]] = []
        for res in rss_results:
            self.repo.update_source_poll_status(
                res["source_name"],
                success=res["success"],
                error=res["error"],
            )
            stats["raw_fetched"] += len(res["items"])
            raw_items.extend(res["items"])

        for res in gdelt_results:
            stats["raw_fetched"] += len(res["items"])
            raw_items.extend(res["items"])

        recent_articles = self.repo.get_recent_articles(hours=96, limit=250)
        new_article_ids: set[int] = set()

        for raw in raw_items:
            cleaned = clean_article_payload(raw)
            if not cleaned["title"] or not cleaned["canonical_url"]:
                continue

            rel = evaluate_accounting_relevance(cleaned)
            if rel["relevance_level"] == "Irrelevant":
                stats["irrelevant_filtered"] += 1
                continue

            cleaned["category"] = rel["category"]
            cleaned["relevance_level"] = rel["relevance_level"]
            cleaned["relevance_score"] = rel["relevance_score"]

            dedup = self.deduplicator.check_duplicate(cleaned, recent_articles, store=self.repo.store)
            if dedup["exists_exact"]:
                continue

            cleaned["is_duplicate"] = dedup["is_duplicate"]
            cleaned["duplicate_of_id"] = dedup["duplicate_of_id"]
            cleaned["event_cluster_id"] = dedup["event_cluster_id"]

            article_id, created = self.repo.insert_article(cleaned)
            if not created:
                continue

            if cleaned["is_duplicate"]:
                stats["duplicates_filtered"] += 1
            else:
                stats["relevant_stored"] += 1
                new_article_ids.add(article_id)
                recent_articles.insert(0, {"id": article_id, **cleaned})

        # Analyze brand-new articles first; only upgrade up to 5 queued rule-based articles if LLM is active & not in cooldown.
        provider_name = str(self.config.get("ai_provider") or "gemini").lower()
        llm_active = provider_name != "rule_based" and not self.analyzer.llm._in_cooldown(provider_name)
        to_analyze = self.repo.get_articles_needing_analysis(
            include_queued_upgrade=llm_active,
            limit=max(max_analyze, 80),
            upgrade_limit=5 if llm_active else 0,
        )
        llm_calls_used = 0
        orig_provider = self.config.get("ai_provider")
        try:
            for art in to_analyze:
                if art.get("is_duplicate"):
                    continue
                is_upgrade = bool(art.get("_is_queued_upgrade"))
                # Skip upgrading old queued articles if LLM hit cooldown or budget during this run
                if is_upgrade and (llm_calls_used >= max_analyze or self.analyzer.llm._in_cooldown(provider_name)):
                    continue
                if llm_calls_used >= max_analyze and str(orig_provider).lower() != "rule_based":
                    self.config.update({"ai_provider": "rule_based"})
                analysis = await self.analyzer.analyze_article(art)
                if analysis.get("analysis_mode") == "llm":
                    llm_calls_used += 1
                    await asyncio.sleep(1.0)  # Polite pacing for Gemini free-tier RPM
                stats["articles_analyzed"] += 1

                if art["id"] in new_article_ids:
                    notif_res = await self.ntfy.evaluate_and_notify(art, analysis)
                    if notif_res.get("action") == "notified":
                        stats["alerts_triggered"] += 1
                        if notif_res.get("delivery_status") == "sent":
                            stats["alerts_sent"] += 1
        finally:
            if str(orig_provider).lower() != "rule_based":
                self.config.update({"ai_provider": orig_provider})

        stats["retries_succeeded"] = await self.ntfy.retry_failed()
        stats["finished_at"] = datetime.now(timezone.utc).isoformat()
        self.repo.log_event(
            f"workflow_{job_mode}",
            "ok",
            f"Polled {stats['sources_polled']} sources, stored {stats['relevant_stored']} relevant items, analyzed {stats['articles_analyzed']}.",
            details=stats,
        )
        return stats

    async def run_daily_report(self, send_ntfy: bool = True) -> dict[str, Any]:
        self.repo.ensure_seeded(DEFAULT_SOURCES)
        res = await self.reports.generate_daily_report(send_ntfy=send_ntfy)
        self.repo.log_event("workflow_daily_report", "ok", f"Generated daily report {res['report_date']}")
        return res

    async def run_weekly_report(self, send_ntfy: bool = True) -> dict[str, Any]:
        self.repo.ensure_seeded(DEFAULT_SOURCES)
        res = await self.reports.generate_weekly_report(send_ntfy=send_ntfy)
        self.repo.log_event("workflow_weekly_report", "ok", f"Generated weekly report {res['report_date']}")
        return res
