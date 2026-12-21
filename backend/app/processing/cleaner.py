"""Cleaning, URL canonicalization, country detection, and competitor/domain entity extraction."""

from __future__ import annotations

import hashlib
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from bs4 import BeautifulSoup

from app.config import TRACKED_COMPETITORS

STRIP_QUERY_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "mc_cid", "mc_eid", "ocid", "ref", "guccounter",
}

COUNTRY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("India", ("india", "indian", "mumbai", "bengaluru", "delhi", "gst", "cbic", "mca", "rbi", "icai", "upi", "tds", "tally", "zoho books", "giddh", "busy accounting", "inr", "rupee")),
    ("United States", ("united states", "u.s.", "us ", "irs", "aicpa", "fasb", "quickbooks", "intuit", "pilot", "bench", "botkeeper", "highradius", "blackline", "zeni")),
    ("United Kingdom", ("united kingdom", "u.k.", "hmrc", "icaew", "london", "mtd", "making tax digital", "accountingweb")),
    ("Australia", ("australia", "ato", "xero", "sydney", "melbourne")),
    ("Canada", ("canada", "cra", "freshbooks", "toronto")),
    ("Eurozone", ("european union", "eu ", "eurozone", "belgium", "odoo", "germany", "france")),
    ("Singapore", ("singapore", "iras", "acra")),
]

COMPETITOR_ALIASES: dict[str, tuple[str, ...]] = {
    "Tally": ("tally", "tallyprime", "tally solutions"),
    "Zoho Books": ("zoho books", "zoho finance"),
    "Giddh": ("giddh",),
    "QuickBooks": ("quickbooks", "intuit quickbooks"),
    "Xero": ("xero",),
    "FreshBooks": ("freshbooks",),
    "Odoo": ("odoo",),
    "Busy Accounting": ("busy accounting", "busy infotech"),
    "Botkeeper": ("botkeeper",),
    "Pilot": ("pilot.com", "pilot bookkeeping", "pilot accounting"),
    "Bench": ("bench accounting", "bench.co"),
    "Bookkeeper360": ("bookkeeper360",),
    "Zeni": ("zeni.ai", "zeni bookkeeping", "zeni finance"),
    "HighRadius": ("highradius",),
    "BlackLine": ("blackline",),
}


def clean_html(raw: str) -> str:
    if not raw:
        return ""
    if "<" in raw and ">" in raw:
        soup = BeautifulSoup(raw, "lxml")
        for tag in soup(["script", "style"]):
            tag.decompose()
        text = soup.get_text(" ", strip=True)
    else:
        text = raw
    return re.sub(r"\s+", " ", text).strip()


def canonicalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        p = urlparse(raw)
        params = [
            (k, v)
            for k, v in parse_qsl(p.query, keep_blank_values=False)
            if k.lower() not in STRIP_QUERY_PARAMS and not k.lower().startswith("utm_")
        ]
        return urlunparse(
            p._replace(
                scheme=(p.scheme or "https").lower(),
                netloc=p.netloc.lower(),
                path=p.path.rstrip("/") or "/",
                query=urlencode(params),
                fragment="",
            )
        )
    except Exception:
        return raw


def compute_content_hash(title: str, summary: str = "") -> str:
    nt = re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()
    ns = re.sub(r"[^a-z0-9]+", " ", (summary or "")[:240].lower()).strip()
    return hashlib.sha256(f"{nt}|{ns}".encode("utf-8")).hexdigest()


def detect_country(text: str, hint: str = "Global") -> str:
    lowered = f" {text.lower()} "
    for country, terms in COUNTRY_RULES:
        if any(t in lowered for t in terms):
            return country
    h = (hint or "").strip()
    return h if h and h.lower() not in {"global", "unknown", ""} else "Global"


def extract_company_mentions(text: str) -> list[str]:
    lowered = f" {text.lower()} "
    found: list[str] = []
    for comp in TRACKED_COMPETITORS:
        name = comp["company_name"]
        aliases = COMPETITOR_ALIASES.get(name, (name.lower(),))
        if any(re.search(rf"\b{re.escape(a)}\b", lowered) for a in aliases):
            found.append(name)
    return found


def clean_article_payload(raw_item: dict[str, Any]) -> dict[str, Any]:
    title = clean_html(str(raw_item.get("title", "")))
    summary = clean_html(str(raw_item.get("raw_summary", "") or raw_item.get("content_summary", ""))) or title
    url = str(raw_item.get("url", "")).strip()
    canonical_url = canonicalize_url(url)
    combined = f"{title} {summary}"
    return {
        "title": title,
        "url": url,
        "canonical_url": canonical_url,
        "source": str(raw_item.get("source", "Unknown")).strip() or "Unknown",
        "source_type": str(raw_item.get("source_type", "rss")),
        "published_at": str(raw_item.get("published_at", "")),
        "collected_at": str(raw_item.get("collected_at", "")),
        "country": detect_country(combined, hint=str(raw_item.get("country_hint", "Global"))),
        "category_hint": str(raw_item.get("category_hint", "Accounting Industry Intelligence")),
        "content_summary": summary[:1500],
        "content_hash": compute_content_hash(title, summary),
        "company_mentions": extract_company_mentions(combined),
        "credibility_score": int(raw_item.get("credibility_score", 9)),
    }
