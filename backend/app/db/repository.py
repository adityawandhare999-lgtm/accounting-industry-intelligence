"""Unified repository factory selecting Supabase cloud storage or local SQLite test mode."""

from __future__ import annotations

import logging
from typing import Any

from app.config import Settings, TRACKED_COMPETITORS
from app.db.sqlite_store import SQLiteStore
from app.db.supabase_store import SupabaseRestStore

logger = logging.getLogger(__name__)


def create_store(settings: Settings) -> SupabaseRestStore | SQLiteStore:
    """Create the configured storage backend (Supabase PostgREST in cloud, SQLite for local tests)."""
    mode = settings.resolve_backend_mode()
    if mode == "supabase_rest":
        if not settings.supabase_url.strip() or not settings.supabase_service_role_key.strip():
            raise ValueError("STORAGE_BACKEND=supabase_rest requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY")
        return SupabaseRestStore(settings.supabase_url.strip(), settings.supabase_service_role_key.strip())
    if mode == "postgres":
        # Reuse SupabaseRestStore only if REST vars set; direct psycopg2 pool can use SQLite fallback if missing
        if settings.supabase_url.strip() and settings.supabase_service_role_key.strip():
            return SupabaseRestStore(settings.supabase_url.strip(), settings.supabase_service_role_key.strip())
        logger.warning("Direct postgres URI provided without REST credentials; using local SQLite mirror.")
    return SQLiteStore(settings.resolved_sqlite_path())


class AccountingRepository:
    """High-level repository wrapping cloud store with safe initialization and analytics queries."""

    def __init__(self, store: SupabaseRestStore | SQLiteStore) -> None:
        self.store = store

    def ensure_seeded(self, default_sources: list[dict[str, Any]]) -> None:
        self.store.seed_competitors(TRACKED_COMPETITORS)
        self.store.sync_source_registry(default_sources)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.store, name)

    def get_dashboard_overview(self) -> dict[str, Any]:
        articles = self.store.query_articles(limit=200)
        competitor_updates = self.store.get_competitor_updates(limit=40)
        regulatory_updates = self.store.get_regulatory_updates(limit=40)
        opportunities = self.store.get_opportunities(limit=50)
        notifications = self.store.get_notifications(limit=30)
        reports = self.store.get_reports(limit=10)
        sources = self.store.get_source_registry()

        from datetime import datetime, timezone
        today = datetime.now(timezone.utc).date().isoformat()
        important_today = [
            a
            for a in articles
            if str(a.get("published_at", "")).startswith(today) and int(a.get("importance_score") or 0) >= 60
        ]
        # Also count recent high-importance if today UTC has timezone boundary
        important_recent = [a for a in articles if int(a.get("importance_score") or 0) >= 60]

        cat_counts: dict[str, int] = {}
        for a in articles:
            cat = a.get("category") or "Other"
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

        return {
            "totals": {
                "articles_monitored": len(articles),
                "important_today": len(important_today) or len(important_recent[:10]),
                "competitor_updates": len(competitor_updates),
                "regulatory_updates": len(regulatory_updates),
                "opportunities_detected": len(opportunities),
                "alerts_sent": sum(1 for n in notifications if n.get("delivery_status") == "sent"),
                "reports_generated": len(reports),
                "sources_enabled": sum(1 for s in sources if s.get("enabled")),
            },
            "category_distribution": [{"category": k, "count": v} for k, v in sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)],
            "latest_developments": sorted(articles, key=lambda x: int(x.get("importance_score") or 0), reverse=True)[:8],
            "latest_competitor_updates": competitor_updates[:5],
            "latest_regulatory_updates": regulatory_updates[:5],
            "top_opportunities": opportunities[:5],
        }
