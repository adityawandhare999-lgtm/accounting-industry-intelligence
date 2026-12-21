"""GDELT 2.0 Doc API collector for global accounting, fintech, and SME automation news."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.collectors.sources import get_publisher_reliability

logger = logging.getLogger(__name__)
GDELT_ENDPOINT = "https://api.gdeltproject.org/api/v2/doc/doc"

GDELT_QUERIES = {
    "industry": {
        "name": "GDELT - Global Accounting & Automation",
        "query": '("automated bookkeeping" OR "AI accounting" OR "bank reconciliation" OR "invoice automation" OR "accounting startup" OR "accounting firm") sourcelang:english',
        "category_hint": "AI and Accounting Automation",
    },
    "competitor": {
        "name": "GDELT - Accounting Competitors",
        "query": '("QuickBooks" OR "Xero" OR "Zoho Books" OR "TallyPrime" OR "HighRadius" OR "BlackLine" OR "Botkeeper") sourcelang:english',
        "category_hint": "Competitor Intelligence",
    },
    "regulatory": {
        "name": "GDELT - Indian Tax & Compliance",
        "query": '("GST India" OR "CBIC" OR "ICAI" OR "MCA notification" OR "e-invoicing India") sourcelang:english',
        "category_hint": "Indian Regulatory Intelligence",
    },
}


def _parse_seendate(seendate: str | None) -> str:
    if not seendate:
        return datetime.now(timezone.utc).isoformat()
    for fmt in ("%Y%m%dT%H%M%SZ", "%Y%m%d%H%M%S"):
        try:
            return datetime.strptime(seendate.strip(), fmt).replace(tzinfo=timezone.utc).isoformat()
        except ValueError:
            continue
    return datetime.now(timezone.utc).isoformat()


class GDELTCollector:
    """Queries free GDELT 2.0 public document index."""

    def __init__(self, max_records: int = 20, timespan: str = "24h") -> None:
        self.max_records = max_records
        self.timespan = timespan

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=2, max=6),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError)),
        reraise=True,
    )
    async def _fetch(self, client: httpx.AsyncClient, query: str) -> dict[str, Any]:
        resp = await client.get(
            GDELT_ENDPOINT,
            params={
                "query": query,
                "mode": "ArtList",
                "maxrecords": str(self.max_records),
                "timespan": self.timespan,
                "sort": "DateDesc",
                "format": "json",
            },
        )
        resp.raise_for_status()
        return resp.json()

    async def collect_mode(self, mode_key: str = "industry") -> dict[str, Any]:
        spec = GDELT_QUERIES.get(mode_key)
        if not spec:
            return {"source_name": f"GDELT-{mode_key}", "success": True, "items": [], "error": ""}
        try:
            await asyncio.sleep(0.3)
            async with httpx.AsyncClient(timeout=16.0, headers={"User-Agent": "AccountingIntelligenceBot/1.0"}) as client:
                payload = await self._fetch(client, spec["query"])
            collected_at = datetime.now(timezone.utc).isoformat()
            items = []
            for art in payload.get("articles") or []:
                title = str(art.get("title", "") or "").strip()
                url = str(art.get("url", "") or "").strip()
                domain = str(art.get("domain", "") or "GDELT").strip()
                if not title or not url:
                    continue
                items.append(
                    {
                        "title": title,
                        "url": url,
                        "source": domain,
                        "feed_name": spec["name"],
                        "source_type": "gdelt",
                        "published_at": _parse_seendate(art.get("seendate")),
                        "collected_at": collected_at,
                        "country_hint": str(art.get("sourcecountry", "") or "Global").strip() or "Global",
                        "category_hint": spec["category_hint"],
                        "raw_summary": title,
                        "credibility_score": get_publisher_reliability(domain, default=9),
                    }
                )
            return {"source_name": spec["name"], "source_type": "gdelt", "success": True, "items": items, "error": ""}
        except Exception as exc:
            logger.warning("GDELT (%s) failed: %s", mode_key, exc)
            return {"source_name": spec["name"], "source_type": "gdelt", "success": False, "items": [], "error": str(exc)}
