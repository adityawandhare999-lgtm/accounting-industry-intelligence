"""ntfy push notification engine (credentials kept strictly in GitHub Secrets / server env)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import RuntimeConfig
from app.intelligence.scoring import classify_alert_tier

logger = logging.getLogger(__name__)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def format_accounting_alert(article: dict[str, Any], analysis: dict[str, Any], tier: str) -> tuple[str, str]:
    category = str(article.get("category", "ACCOUNTING INDUSTRY")).upper()
    rel_level = str(article.get("relevance_level", "Moderately relevant")).upper()
    score = int(analysis.get("importance_score", 0))
    opps = analysis.get("opportunities") or []
    opp_line = opps[0]["title"] if opps else analysis.get("our_business_meaning", "Monitor impact on SME reconciliation and bookkeeping services.")

    title = f"ACCOUNTING INDUSTRY ALERT [{tier.upper()} {score}/100]"
    body = (
        f"CATEGORY: {category}\n\n"
        f"DEVELOPMENT:\n{article.get('title', '')}\n\n"
        f"AI ANALYSIS:\n{analysis.get('summary', '')}\n\n"
        f"BUSINESS RELEVANCE: {rel_level}\n\n"
        f"POTENTIAL OPPORTUNITY:\n{opp_line}\n\n"
        f"IMPORTANCE: {score}/100\n"
        f"PUBLISHED: {article.get('published_at', '')}\n"
        f"SOURCE: {article.get('source', '')} — {article.get('url', '')}"
    )
    return title, body


class NtfyClient:
    """Sends HTTP alerts to Android via ntfy without exposing topics or tokens to the frontend."""

    def __init__(self, config: RuntimeConfig, store: Any) -> None:
        self.config = config
        self.store = store

    def _build_target(
        self,
        title: str,
        priority: str,
        *,
        tags: list[str] | None = None,
        click_url: str | None = None,
    ) -> tuple[str | None, dict[str, str] | None]:
        server = (self.config.base.ntfy_server_url or "https://ntfy.sh").rstrip("/")
        topic = (self.config.base.ntfy_topic or "").strip()
        if not topic:
            return None, None
        safe_title = title.encode("ascii", "ignore").decode("ascii").strip() or "Accounting Intelligence Alert"
        headers = {
            "Title": safe_title[:200],
            "Priority": priority if priority in {"min", "low", "default", "high", "urgent"} else "default",
            "Content-Type": "text/plain; charset=utf-8",
        }
        if tags:
            headers["Tags"] = ",".join(tags)
        if click_url and click_url.startswith(("http://", "https://")):
            headers["Click"] = click_url
        token = (self.config.base.ntfy_token or "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return f"{server}/{topic}", headers

    async def _post(self, url: str, headers: dict[str, str], message: str) -> tuple[bool, str]:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, headers=headers, content=message.encode("utf-8"))
            if 200 <= resp.status_code < 300:
                return True, ""
            return False, f"HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            return False, str(exc)

    async def send_notification(
        self,
        *,
        title: str,
        message: str,
        priority: str = "default",
        tags: list[str] | None = None,
        click_url: str = "",
        article_id: int | None = None,
        category: str = "",
        importance_score: int = 0,
        notification_type: str = "immediate",
    ) -> dict[str, Any]:
        target, headers = self._build_target(title, priority, tags=tags, click_url=click_url)
        notif_id = self.store.create_notification(
            {
                "article_id": article_id,
                "notification_type": notification_type,
                "priority": priority,
                "title": title,
                "category": category,
                "importance_score": importance_score,
                "source_url": click_url,
                "message": message,
                "delivery_status": "pending",
            }
        )
        if not target or headers is None:
            err = "NTFY_TOPIC secret not configured; logged locally without external push."
            self.store.update_notification_status(notif_id, "skipped_no_topic", error_message=err)
            return {"id": notif_id, "delivery_status": "skipped_no_topic", "error": err}

        ok, err = await self._post(target, headers, message)
        if ok:
            self.store.update_notification_status(notif_id, "sent", sent_at=utc_now_iso(), error_message="")
            return {"id": notif_id, "delivery_status": "sent", "error": ""}

        self.store.update_notification_status(notif_id, "failed", retry_count=1, error_message=err)
        self.store.log_event("ntfy", "error", f"Failed alert #{notif_id}: {err}")
        return {"id": notif_id, "delivery_status": "failed", "error": err}

    async def evaluate_and_notify(self, article: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
        if article.get("is_duplicate"):
            return {"action": "skipped_duplicate"}
        enabled_cats = set(self.config.get("enabled_categories") or [])
        if enabled_cats and article.get("category") not in enabled_cats:
            return {"action": "skipped_disabled_category"}

        score = int(analysis.get("importance_score", 0))
        tier = classify_alert_tier(
            score,
            critical_threshold=int(self.config.get("alert_critical_threshold")),
            important_threshold=int(self.config.get("alert_important_threshold")),
            moderate_threshold=int(self.config.get("alert_moderate_threshold")),
        )
        if tier["action"] != "send_immediately":
            return {"action": tier["action"], "tier": tier["tier"], "score": score}

        cluster_id = str(article.get("event_cluster_id") or "")
        if self.store.has_recent_cluster_notification(cluster_id, hours=24, current_score=score):
            return {"action": "skipped_cluster_dedup", "score": score}

        title, body = format_accounting_alert(article, analysis, tier["tier"])
        tags = ["briefcase"] if article.get("category") == "Business Opportunity Radar" else ["bell"]
        res = await self.send_notification(
            title=title,
            message=body,
            priority=tier["ntfy_priority"],
            tags=tags,
            click_url=str(article.get("url", "")),
            article_id=article.get("id"),
            category=str(article.get("category", "")),
            importance_score=score,
            notification_type="immediate",
        )
        return {"action": "notified", "tier": tier["tier"], "score": score, **res}

    async def retry_failed(self) -> int:
        pending = self.store.get_failed_notifications(max_retries=4)
        succeeded = 0
        for item in pending:
            target, headers = self._build_target(
                item.get("title") or "Accounting Alert",
                item.get("priority") or "default",
                click_url=item.get("source_url") or None,
            )
            if not target or headers is None:
                continue
            ok, err = await self._post(target, headers, item["message"])
            retries = int(item.get("retry_count", 0)) + 1
            if ok:
                self.store.update_notification_status(
                    item["id"], "sent", sent_at=utc_now_iso(), retry_count=retries, error_message=""
                )
                succeeded += 1
            else:
                self.store.update_notification_status(
                    item["id"], "permanently_failed" if retries >= 4 else "failed", retry_count=retries, error_message=err
                )
        return succeeded
