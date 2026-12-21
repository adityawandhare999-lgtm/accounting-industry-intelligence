"""RSS/Atom collector with incremental polling, rate limiting, and retry resilience."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import feedparser
import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.collectors.sources import get_publisher_reliability

logger = logging.getLogger(__name__)
USER_AGENT = "AccountingIntelligenceBot/1.0 (+https://github.com/accounting-intelligence)"


def parse_timestamp(entry: Any) -> str:
    for attr in ("published_parsed", "updated_parsed"):
        parsed = getattr(entry, attr, None) or (entry.get(attr) if isinstance(entry, dict) else None)
        if parsed:
            try:
                return datetime(*parsed[:6], tzinfo=timezone.utc).isoformat()
            except (TypeError, ValueError):
                pass
    for attr in ("published", "updated", "pubDate"):
        raw = getattr(entry, attr, None) or (entry.get(attr) if isinstance(entry, dict) else None)
        if raw:
            try:
                dt = parsedate_to_datetime(str(raw))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc).isoformat()
            except (TypeError, ValueError):
                try:
                    dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    return dt.astimezone(timezone.utc).isoformat()
                except ValueError:
                    pass
    return datetime.now(timezone.utc).isoformat()


class RSSCollector:
    """Fetches due RSS/Atom sources safely without paywall bypassing or aggressive scraping."""

    def __init__(self, max_concurrency: int = 4, delay_sec: float = 0.25, max_items_per_feed: int = 20) -> None:
        self.semaphore = asyncio.Semaphore(max_concurrency)
        self.delay_sec = delay_sec
        self.max_items_per_feed = max_items_per_feed

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError)),
        reraise=True,
    )
    async def _get_bytes(self, client: httpx.AsyncClient, url: str) -> bytes:
        resp = await client.get(url, follow_redirects=True)
        resp.raise_for_status()
        return resp.content

    async def collect_one(self, client: httpx.AsyncClient, src: dict[str, Any]) -> dict[str, Any]:
        async with self.semaphore:
            await asyncio.sleep(self.delay_sec)
            name = src["source_name"]
            try:
                content = await self._get_bytes(client, src["source_url"])
                parsed = feedparser.parse(content)
                collected_at = datetime.now(timezone.utc).isoformat()
                items: list[dict[str, Any]] = []

                for entry in (parsed.entries or [])[: self.max_items_per_feed]:
                    title = str(entry.get("title", "") or "").strip()
                    link = str(entry.get("link", "") or "").strip()
                    if not title or not link:
                        continue

                    publisher = name
                    entry_source = entry.get("source")
                    if isinstance(entry_source, dict) and entry_source.get("title"):
                        publisher = str(entry_source["title"]).strip()
                    elif hasattr(entry_source, "title") and getattr(entry_source, "title"):
                        publisher = str(getattr(entry_source, "title")).strip()

                    if " - " in title and publisher != name and title.endswith(f" - {publisher}"):
                        title = title[: -(len(publisher) + 3)].strip()

                    summary_html = str(entry.get("summary", "") or entry.get("description", "") or "")
                    cred = max(
                        int(src.get("reliability_rating", 10)) if publisher == name else 8,
                        get_publisher_reliability(publisher, default=int(src.get("reliability_rating", 10))),
                    )

                    items.append(
                        {
                            "title": title,
                            "url": link,
                            "source": publisher,
                            "feed_name": name,
                            "source_type": src.get("source_type", "rss"),
                            "published_at": parse_timestamp(entry),
                            "collected_at": collected_at,
                            "country_hint": src.get("country_hint", "Global"),
                            "category_hint": src.get("category_hint", "Accounting Industry Intelligence"),
                            "raw_summary": summary_html,
                            "credibility_score": cred,
                        }
                    )

                return {
                    "source_name": name,
                    "source_type": src.get("source_type", "rss"),
                    "success": True,
                    "items": items,
                    "error": "",
                }
            except Exception as exc:
                logger.warning("RSS feed failed (%s): %s", name, exc)
                return {
                    "source_name": name,
                    "source_type": src.get("source_type", "rss"),
                    "success": False,
                    "items": [],
                    "error": str(exc),
                }

    async def collect_sources(self, sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not sources:
            return []
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        }
        async with httpx.AsyncClient(timeout=18.0, headers=headers) as client:
            return await asyncio.gather(*(self.collect_one(client, s) for s in sources))
