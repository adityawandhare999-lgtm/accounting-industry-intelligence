"""Supabase PostgREST HTTP storage backend with automatic retries and full schema parity."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SupabaseRestStore:
    """Persists and queries Accounting Industry Intelligence data in Supabase PostgreSQL over PostgREST."""

    def __init__(self, supabase_url: str, service_role_key: str) -> None:
        self.base_url = supabase_url.rstrip("/") + "/rest/v1"
        self.headers = {
            "apikey": service_role_key,
            "Content-Type": "application/json",
        }
        # New sb_secret_ keys must be sent on `apikey` only; legacy service_role JWTs also pass Bearer.
        if service_role_key.startswith("eyJ"):
            self.headers["Authorization"] = f"Bearer {service_role_key}"
        self._client = httpx.Client(timeout=20.0, headers=self.headers)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=6),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError)),
        reraise=True,
    )
    def _req(
        self,
        method: str,
        table: str,
        *,
        params: dict[str, str] | None = None,
        json_body: Any = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        headers = {**self.headers, **(extra_headers or {})}
        try:
            resp = self._client.request(method, f"{self.base_url}/{table}", params=params, json=json_body, headers=headers)
        except httpx.TransportError:
            self._client = httpx.Client(timeout=20.0, headers=self.headers)
            raise
        if resp.status_code >= 500:
            resp.raise_for_status()
        if resp.status_code >= 400:
            raise RuntimeError(f"Supabase REST {method} /{table} HTTP {resp.status_code}: {resp.text[:300]}")
        if not resp.text:
            return None
        return resp.json()

    # --- Settings ---
    def get_settings(self) -> dict[str, str]:
        rows = self._req("GET", "dashboard_settings", params={"select": "key,value"}) or []
        return {r["key"]: r["value"] for r in rows}

    def save_settings(self, items: dict[str, str]) -> None:
        if not items:
            return
        now = utc_now_iso()
        payload = [{"key": k, "value": v, "updated_at": now} for k, v in items.items()]
        self._req(
            "POST",
            "dashboard_settings",
            params={"on_conflict": "key"},
            json_body=payload,
            extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    # --- Seed / Registry ---
    def seed_competitors(self, competitors: list[dict[str, str]]) -> None:
        now = utc_now_iso()
        payload = [
            {
                "company_name": c["company_name"],
                "website": c.get("website", ""),
                "category": c.get("category", "Accounting Software"),
                "description": c.get("description", ""),
                "created_at": now,
            }
            for c in competitors
        ]
        self._req(
            "POST",
            "competitors",
            params={"on_conflict": "company_name"},
            json_body=payload,
            extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    def sync_source_registry(self, sources: list[dict[str, Any]]) -> None:
        payload = [
            {
                "source_name": s["source_name"],
                "source_url": s["source_url"],
                "source_type": s["source_type"],
                "polling_interval": int(s.get("polling_interval", 30)),
                "reliability_rating": int(s.get("reliability_rating", 10)),
                "enabled": bool(s.get("enabled", True)),
                "category_hint": s.get("category_hint", "Accounting Industry Intelligence"),
                "country_hint": s.get("country_hint", "Global"),
            }
            for s in sources
        ]
        self._req(
            "POST",
            "source_registry",
            params={"on_conflict": "source_name"},
            json_body=payload,
            extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    def get_sources_due_for_polling(self, source_type: str | None = None, force: bool = False) -> list[dict[str, Any]]:
        params: dict[str, str] = {"select": "*", "enabled": "eq.true"}
        if source_type:
            params["source_type"] = f"eq.{source_type}"
        rows = self._req("GET", "source_registry", params=params) or []
        if force:
            return rows
        now = datetime.now(timezone.utc)
        due = []
        for r in rows:
            last = r.get("last_polled_at")
            if not last:
                due.append(r)
                continue
            try:
                last_dt = datetime.fromisoformat(str(last).replace("Z", "+00:00"))
                if (now - last_dt).total_seconds() >= max(5, int(r.get("polling_interval", 30)) - 2) * 60:
                    due.append(r)
            except ValueError:
                due.append(r)
        return due

    def update_source_poll_status(self, source_name: str, *, success: bool, error: str = "") -> None:
        now = utc_now_iso()
        existing = self._req(
            "GET",
            "source_registry",
            params={"select": "consecutive_failures", "source_name": f"eq.{source_name}"},
        ) or []
        prev_fails = int(existing[0]["consecutive_failures"]) if existing else 0
        body: dict[str, Any] = {
            "last_polled_at": now,
            "consecutive_failures": 0 if success else prev_fails + 1,
            "last_error": error[:400],
        }
        if success:
            body["last_success_at"] = now
        self._req(
            "PATCH",
            "source_registry",
            params={"source_name": f"eq.{source_name}"},
            json_body=body,
        )

    def get_source_registry(self) -> list[dict[str, Any]]:
        return self._req("GET", "source_registry", params={"select": "*", "order": "source_name.asc"}) or []

    # --- Articles ---
    def get_article_by_canonical_url(self, canonical_url: str) -> dict[str, Any] | None:
        rows = self._req(
            "GET",
            "articles",
            params={"select": "*", "canonical_url": f"eq.{canonical_url}", "limit": "1"},
        ) or []
        return rows[0] if rows else None

    def get_article_by_content_hash(self, content_hash: str) -> dict[str, Any] | None:
        rows = self._req(
            "GET",
            "articles",
            params={"select": "*", "content_hash": f"eq.{content_hash}", "limit": "1"},
        ) or []
        return rows[0] if rows else None

    def get_recent_articles(self, hours: int = 96, limit: int = 250) -> list[dict[str, Any]]:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        return (
            self._req(
                "GET",
                "articles",
                params={
                    "select": "*",
                    "collected_at": f"gte.{cutoff}",
                    "order": "published_at.desc",
                    "limit": str(limit),
                },
            )
            or []
        )

    def insert_article(self, data: dict[str, Any]) -> tuple[int, bool]:
        existing = self.get_article_by_canonical_url(data["canonical_url"])
        if existing:
            return int(existing["id"]), False
        payload = {
            "title": data["title"],
            "url": data["url"],
            "canonical_url": data["canonical_url"],
            "source": data["source"],
            "source_type": data.get("source_type", "rss"),
            "published_at": data["published_at"],
            "collected_at": data.get("collected_at", utc_now_iso()),
            "country": data.get("country", "Global"),
            "category": data.get("category", "Accounting Industry Intelligence"),
            "content_summary": data.get("content_summary", ""),
            "content_hash": data["content_hash"],
            "company_mentions": data.get("company_mentions", []),
            "relevance_level": data.get("relevance_level", "Moderately relevant"),
            "credibility_score": int(data.get("credibility_score", 9)),
            "is_duplicate": bool(data.get("is_duplicate", False)),
            "duplicate_of_id": data.get("duplicate_of_id"),
            "event_cluster_id": data.get("event_cluster_id", ""),
        }
        inserted = self._req(
            "POST",
            "articles",
            json_body=payload,
            extra_headers={"Prefer": "return=representation"},
        )
        return int(inserted[0]["id"]), True

    def get_articles_needing_analysis(
        self,
        include_queued_upgrade: bool = False,
        limit: int = 25,
        upgrade_limit: int = 5,
    ) -> list[dict[str, Any]]:
        rows = (
            self._req(
                "GET",
                "articles",
                params={
                    "select": "*,ai_analysis(id,is_queued_for_llm)",
                    "is_duplicate": "eq.false",
                    "order": "collected_at.desc",
                    "limit": str(max(limit * 3, 220)),
                },
            )
            or []
        )
        fresh: list[dict[str, Any]] = []
        queued: list[dict[str, Any]] = []
        for r in rows:
            ai = r.pop("ai_analysis", None)
            if not ai:
                r["_is_queued_upgrade"] = False
                fresh.append(r)
            elif include_queued_upgrade:
                is_q = (isinstance(ai, list) and ai and ai[0].get("is_queued_for_llm")) or (
                    isinstance(ai, dict) and ai.get("is_queued_for_llm")
                )
                if is_q and len(queued) < upgrade_limit:
                    r["_is_queued_upgrade"] = True
                    queued.append(r)
        return [*fresh[:limit], *queued[:upgrade_limit]]

    def query_articles(
        self,
        *,
        category: str | None = None,
        country: str | None = None,
        company: str | None = None,
        source: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        min_importance: int | None = None,
        relevance: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        params: dict[str, str] = {
            "select": "*,ai_analysis(*)",
            "is_duplicate": "eq.false",
            "order": "published_at.desc",
            "limit": str(limit),
            "offset": str(offset),
        }
        if category and category.lower() != "all":
            params["category"] = f"eq.{category}"
        if country and country.lower() != "all":
            params["country"] = f"eq.{country}"
        if source and source.lower() != "all":
            params["source"] = f"ilike.*{source}*"
        if relevance and relevance.lower() != "all":
            params["relevance_level"] = f"eq.{relevance}"
        if date_from:
            params["published_at"] = f"gte.{date_from}"
        rows = self._req("GET", "articles", params=params) or []

        flattened: list[dict[str, Any]] = []
        for r in rows:
            ai_raw = r.pop("ai_analysis", None)
            ai = ai_raw[0] if isinstance(ai_raw, list) and ai_raw else (ai_raw if isinstance(ai_raw, dict) else {})
            merged = {
                **r,
                "relevance_score": ai.get("relevance_score", 0),
                "importance_score": ai.get("importance_score", 0),
                "ai_summary": ai.get("summary", ""),
                "key_development": ai.get("key_development", ""),
                "business_impact": ai.get("business_impact", ""),
                "confidence": ai.get("confidence", 0),
                "evidence": ai.get("evidence", ""),
                "analysis_timestamp": ai.get("analysis_timestamp", ""),
                "what_happened": ai.get("what_happened", ""),
                "who_involved": ai.get("who_involved", ""),
                "where_happened": ai.get("where_happened", ""),
                "why_important": ai.get("why_important", ""),
                "industry_effect": ai.get("industry_effect", ""),
                "our_business_meaning": ai.get("our_business_meaning", ""),
                "facts_vs_inference": ai.get("facts_vs_inference", ""),
                "score_breakdown": ai.get("score_breakdown", {}),
                "analysis_mode": ai.get("analysis_mode", ""),
                "provider": ai.get("provider", ""),
                "model": ai.get("model", ""),
            }
            if date_to:
                end_str = f"{date_to}T23:59:59" if len(date_to) == 10 else date_to
                if str(merged.get("published_at", "")) > end_str:
                    continue
            if min_importance is not None and int(merged.get("importance_score") or 0) < int(min_importance):
                continue
            if company and company.lower() != "all":
                if not any(company.lower() in str(c).lower() for c in (merged.get("company_mentions") or [])):
                    continue
            if search:
                blob = f"{merged.get('title','')} {merged.get('content_summary','')} {merged.get('ai_summary','')}".lower()
                if search.lower() not in blob:
                    continue
            flattened.append(merged)
        return flattened

    # --- AI Analysis ---
    def upsert_analysis(self, data: dict[str, Any]) -> int:
        payload = {
            "article_id": int(data["article_id"]),
            "relevance_score": int(data.get("relevance_score", 0)),
            "importance_score": int(data.get("importance_score", 0)),
            "summary": data["summary"],
            "key_development": data.get("key_development", ""),
            "business_impact": data.get("business_impact", ""),
            "confidence": int(data.get("confidence", 50)),
            "evidence": data.get("evidence", ""),
            "analysis_timestamp": data.get("analysis_timestamp", utc_now_iso()),
            "what_happened": data.get("what_happened", ""),
            "who_involved": data.get("who_involved", ""),
            "where_happened": data.get("where_happened", ""),
            "why_important": data.get("why_important", ""),
            "industry_effect": data.get("industry_effect", ""),
            "our_business_meaning": data.get("our_business_meaning", ""),
            "facts_vs_inference": data.get("facts_vs_inference", ""),
            "score_breakdown": data.get("score_breakdown", {}),
            "analysis_mode": data.get("analysis_mode", "rule_based"),
            "provider": data.get("provider", "rule_based"),
            "model": data.get("model", "deterministic-v1"),
            "is_queued_for_llm": bool(data.get("is_queued_for_llm", False)),
        }
        res = self._req(
            "POST",
            "ai_analysis",
            params={"on_conflict": "article_id"},
            json_body=payload,
            extra_headers={"Prefer": "resolution=merge-duplicates,return=representation"},
        )
        return int(res[0]["id"]) if res else 0

    # --- Competitors ---
    def get_competitors(self) -> list[dict[str, Any]]:
        return self._req("GET", "competitors", params={"select": "*", "order": "company_name.asc"}) or []

    def upsert_competitor_update(self, data: dict[str, Any]) -> int:
        payload = {
            "competitor_id": int(data["competitor_id"]),
            "article_id": data.get("article_id"),
            "update_type": data.get("update_type", "Product Update"),
            "description": data["description"],
            "detected_at": data.get("detected_at", utc_now_iso()),
            "what_changed": data.get("what_changed", ""),
            "why_introduced": data.get("why_introduced", ""),
            "benefiting_customers": data.get("benefiting_customers", ""),
            "competitive_advantage": data.get("competitive_advantage", ""),
            "service_impact": data.get("service_impact", ""),
            "differentiation_opportunity": data.get("differentiation_opportunity", ""),
            "source_url": data.get("source_url", ""),
        }
        res = self._req(
            "POST",
            "competitor_updates",
            params={"on_conflict": "competitor_id,article_id"},
            json_body=payload,
            extra_headers={"Prefer": "resolution=merge-duplicates,return=representation"},
        )
        return int(res[0]["id"]) if res else 0

    def get_competitor_updates(self, competitor_id: int | None = None, limit: int = 100) -> list[dict[str, Any]]:
        params: dict[str, str] = {
            "select": "*,competitors(company_name,category)",
            "order": "detected_at.desc",
            "limit": str(limit),
        }
        if competitor_id:
            params["competitor_id"] = f"eq.{competitor_id}"
        rows = self._req("GET", "competitor_updates", params=params) or []
        out = []
        for r in rows:
            comp = r.pop("competitors", {}) or {}
            out.append({**r, "company_name": comp.get("company_name", ""), "company_category": comp.get("category", "")})
        return out

    # --- Opportunities ---
    def upsert_opportunity(self, data: dict[str, Any]) -> int:
        payload = {
            "title": data["title"],
            "problem": data["problem"],
            "target_customer": data.get("target_customer", "SMEs"),
            "potential_solution": data["potential_solution"],
            "demand_evidence": data.get("demand_evidence", ""),
            "competition_level": data.get("competition_level", "Medium"),
            "feasibility": data.get("feasibility", "Medium"),
            "relevance_score": int(data.get("relevance_score", 60)),
            "source_articles": data.get("source_articles", []),
            "existing_alternatives": data.get("existing_alternatives", ""),
            "required_technology": data.get("required_technology", ""),
            "operational_difficulty": data.get("operational_difficulty", "Medium"),
            "is_bookmarked": bool(data.get("is_bookmarked", False)),
            "notes": data.get("notes", ""),
            "dedup_key": data["dedup_key"],
            "created_at": data.get("created_at", utc_now_iso()),
        }
        res = self._req(
            "POST",
            "opportunities",
            params={"on_conflict": "dedup_key"},
            json_body=payload,
            extra_headers={"Prefer": "resolution=merge-duplicates,return=representation"},
        )
        return int(res[0]["id"]) if res else 0

    def get_opportunities(self, bookmarked_only: bool = False, limit: int = 100) -> list[dict[str, Any]]:
        params: dict[str, str] = {
            "select": "*",
            "order": "is_bookmarked.desc,relevance_score.desc,created_at.desc",
            "limit": str(limit),
        }
        if bookmarked_only:
            params["is_bookmarked"] = "eq.true"
        return self._req("GET", "opportunities", params=params) or []

    def toggle_opportunity_bookmark(self, opportunity_id: int, bookmarked: bool, notes: str | None = None) -> dict[str, Any] | None:
        body: dict[str, Any] = {"is_bookmarked": bookmarked}
        if notes is not None:
            body["notes"] = notes
        res = self._req(
            "PATCH",
            "opportunities",
            params={"id": f"eq.{opportunity_id}"},
            json_body=body,
            extra_headers={"Prefer": "return=representation"},
        )
        return res[0] if res else None

    # --- Regulatory ---
    def upsert_regulatory_update(self, data: dict[str, Any]) -> int:
        payload = {
            "authority": data["authority"],
            "title": data["title"],
            "announcement_date": data.get("announcement_date", ""),
            "effective_date": data.get("effective_date", "Not specified"),
            "category": data.get("category", "Indian Regulatory Intelligence"),
            "official_url": data["official_url"],
            "verified_status": data.get("verified_status", "Official Notification"),
            "affected_business_area": data.get("affected_business_area", ""),
            "ai_explanation": data.get("ai_explanation", ""),
            "article_id": data.get("article_id"),
            "created_at": data.get("created_at", utc_now_iso()),
        }
        res = self._req(
            "POST",
            "regulatory_updates",
            params={"on_conflict": "official_url"},
            json_body=payload,
            extra_headers={"Prefer": "resolution=merge-duplicates,return=representation"},
        )
        return int(res[0]["id"]) if res else 0

    def get_regulatory_updates(self, authority: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        params: dict[str, str] = {"select": "*", "order": "created_at.desc", "limit": str(limit)}
        if authority and authority.lower() != "all":
            params["authority"] = f"ilike.{authority}"
        return self._req("GET", "regulatory_updates", params=params) or []

    # --- Notifications ---
    def has_recent_cluster_notification(self, cluster_id: str, hours: int = 24, current_score: int = 0) -> bool:
        if not cluster_id:
            return False
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        rows = (
            self._req(
                "GET",
                "notifications",
                params={
                    "select": "importance_score,articles!inner(event_cluster_id)",
                    "articles.event_cluster_id": f"eq.{cluster_id}",
                    "created_at": f"gte.{cutoff}",
                },
            )
            or []
        )
        if not rows:
            return False
        max_score = max(int(r.get("importance_score") or 0) for r in rows)
        return current_score < max_score + 12

    def create_notification(self, data: dict[str, Any]) -> int:
        res = self._req(
            "POST",
            "notifications",
            json_body={
                "article_id": data.get("article_id"),
                "notification_type": data.get("notification_type", "immediate"),
                "priority": data.get("priority", "default"),
                "title": data.get("title", ""),
                "category": data.get("category", ""),
                "importance_score": int(data.get("importance_score", 0)),
                "source_url": data.get("source_url", ""),
                "message": data["message"],
                "sent_at": data.get("sent_at"),
                "delivery_status": data.get("delivery_status", "pending"),
                "retry_count": int(data.get("retry_count", 0)),
                "error_message": data.get("error_message", ""),
                "created_at": data.get("created_at", utc_now_iso()),
            },
            extra_headers={"Prefer": "return=representation"},
        )
        return int(res[0]["id"]) if res else 0

    def update_notification_status(
        self,
        notif_id: int,
        delivery_status: str,
        *,
        sent_at: str | None = None,
        retry_count: int | None = None,
        error_message: str = "",
    ) -> None:
        body: dict[str, Any] = {"delivery_status": delivery_status, "error_message": error_message}
        if sent_at is not None:
            body["sent_at"] = sent_at
        if retry_count is not None:
            body["retry_count"] = retry_count
        self._req("PATCH", "notifications", params={"id": f"eq.{notif_id}"}, json_body=body)

    def get_failed_notifications(self, max_retries: int = 4) -> list[dict[str, Any]]:
        return (
            self._req(
                "GET",
                "notifications",
                params={
                    "select": "*",
                    "delivery_status": "in.(failed,pending)",
                    "retry_count": f"lt.{max_retries}",
                    "order": "created_at.asc",
                    "limit": "20",
                },
            )
            or []
        )

    def get_notifications(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._req("GET", "notifications", params={"select": "*", "order": "created_at.desc", "limit": str(limit)}) or []

    # --- Reports ---
    def upsert_report(
        self,
        report_type: str,
        report_date: str,
        report_content: str,
        report_data: dict[str, Any],
        sent_via_ntfy: bool = False,
    ) -> int:
        res = self._req(
            "POST",
            "reports",
            params={"on_conflict": "report_type,report_date"},
            json_body={
                "report_type": report_type,
                "report_date": report_date,
                "report_content": report_content,
                "report_data": report_data,
                "sent_via_ntfy": sent_via_ntfy,
                "created_at": utc_now_iso(),
            },
            extra_headers={"Prefer": "resolution=merge-duplicates,return=representation"},
        )
        return int(res[0]["id"]) if res else 0

    def get_reports(self, report_type: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
        params: dict[str, str] = {"select": "*", "order": "report_date.desc,created_at.desc", "limit": str(limit)}
        if report_type and report_type.lower() != "all":
            params["report_type"] = f"eq.{report_type}"
        return self._req("GET", "reports", params=params) or []

    # --- Logs & Quota ---
    def log_event(self, component: str, status: str, error_message: str = "", details: dict[str, Any] | None = None) -> None:
        self._req(
            "POST",
            "system_logs",
            json_body={
                "component": component,
                "status": status,
                "error_message": error_message,
                "details": details or {},
                "timestamp": utc_now_iso(),
            },
            extra_headers={"Prefer": "return=minimal"},
        )

    def get_system_logs(self, limit: int = 60) -> list[dict[str, Any]]:
        return self._req("GET", "system_logs", params={"select": "*", "order": "id.desc", "limit": str(limit)}) or []

    def record_api_usage(self, provider: str, *, success: bool, cooldown_minutes: int | None = None, error: str = "") -> None:
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat()
        existing = self._req("GET", "api_quota_state", params={"select": "*", "provider": f"eq.{provider}"}) or []
        req = 0
        fail = 0
        if existing and str(existing[0].get("updated_at", "")).startswith(now_dt.date().isoformat()):
            req = int(existing[0].get("requests_today") or 0)
            fail = int(existing[0].get("failures_today") or 0)
        req += 1
        if not success:
            fail += 1
        until = (now_dt + timedelta(minutes=cooldown_minutes)).isoformat() if cooldown_minutes else None
        safe_error = re.sub(r"([?&](?:key|api_key|token)=)[^&\s'\"]+", r"\1REDACTED", error, flags=re.IGNORECASE)
        safe_error = re.sub(r"\b(AQ\.[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{12,}|sb_secret_[A-Za-z0-9_-]+)\b", "REDACTED_KEY", safe_error)
        payload: dict[str, Any] = {
            "provider": provider,
            "requests_today": req,
            "failures_today": fail,
            "last_error": safe_error[:400],
            "updated_at": now,
            "quota_exhausted_until": until if cooldown_minutes else (None if success else (existing[0].get("quota_exhausted_until") if existing else None)),
        }
        self._req(
            "POST",
            "api_quota_state",
            params={"on_conflict": "provider"},
            json_body=payload,
            extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    def get_api_quota_states(self) -> list[dict[str, Any]]:
        return self._req("GET", "api_quota_state", params={"select": "*"}) or []
