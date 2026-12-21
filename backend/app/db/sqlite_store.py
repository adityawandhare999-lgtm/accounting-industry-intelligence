"""Local SQLite store mirroring the Supabase schema for pytest and offline dry-run demos."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

SQLITE_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    canonical_url TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'rss',
    published_at TEXT NOT NULL,
    collected_at TEXT NOT NULL,
    country TEXT NOT NULL DEFAULT 'Global',
    category TEXT NOT NULL DEFAULT 'Accounting Industry Intelligence',
    content_summary TEXT NOT NULL DEFAULT '',
    content_hash TEXT NOT NULL,
    company_mentions TEXT NOT NULL DEFAULT '[]',
    relevance_level TEXT NOT NULL DEFAULT 'Moderately relevant',
    credibility_score INTEGER NOT NULL DEFAULT 9,
    is_duplicate INTEGER NOT NULL DEFAULT 0,
    duplicate_of_id INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    event_cluster_id TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS ai_analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL UNIQUE REFERENCES articles(id) ON DELETE CASCADE,
    relevance_score INTEGER NOT NULL DEFAULT 0,
    importance_score INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL,
    key_development TEXT NOT NULL DEFAULT '',
    business_impact TEXT NOT NULL DEFAULT '',
    confidence INTEGER NOT NULL DEFAULT 50,
    evidence TEXT NOT NULL DEFAULT '',
    analysis_timestamp TEXT NOT NULL,
    what_happened TEXT NOT NULL DEFAULT '',
    who_involved TEXT NOT NULL DEFAULT '',
    where_happened TEXT NOT NULL DEFAULT '',
    why_important TEXT NOT NULL DEFAULT '',
    industry_effect TEXT NOT NULL DEFAULT '',
    our_business_meaning TEXT NOT NULL DEFAULT '',
    facts_vs_inference TEXT NOT NULL DEFAULT '',
    score_breakdown TEXT NOT NULL DEFAULT '{}',
    analysis_mode TEXT NOT NULL DEFAULT 'rule_based',
    provider TEXT NOT NULL DEFAULT 'rule_based',
    model TEXT NOT NULL DEFAULT 'deterministic-v1',
    is_queued_for_llm INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS competitors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL UNIQUE,
    website TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Accounting Software',
    description TEXT NOT NULL DEFAULT '',
    target_customers TEXT NOT NULL DEFAULT '',
    service_offerings TEXT NOT NULL DEFAULT '',
    verified_pricing_notes TEXT NOT NULL DEFAULT 'Pricing verified only from official linked disclosures.',
    known_capabilities TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS competitor_updates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    competitor_id INTEGER NOT NULL REFERENCES competitors(id) ON DELETE CASCADE,
    article_id INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    update_type TEXT NOT NULL DEFAULT 'Product Update',
    description TEXT NOT NULL,
    detected_at TEXT NOT NULL,
    what_changed TEXT NOT NULL DEFAULT '',
    why_introduced TEXT NOT NULL DEFAULT '',
    benefiting_customers TEXT NOT NULL DEFAULT '',
    competitive_advantage TEXT NOT NULL DEFAULT '',
    service_impact TEXT NOT NULL DEFAULT '',
    differentiation_opportunity TEXT NOT NULL DEFAULT '',
    source_url TEXT NOT NULL DEFAULT '',
    UNIQUE(competitor_id, article_id)
);

CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    problem TEXT NOT NULL,
    target_customer TEXT NOT NULL DEFAULT 'SMEs',
    potential_solution TEXT NOT NULL,
    demand_evidence TEXT NOT NULL DEFAULT '',
    competition_level TEXT NOT NULL DEFAULT 'Medium',
    feasibility TEXT NOT NULL DEFAULT 'Medium',
    relevance_score INTEGER NOT NULL DEFAULT 0,
    source_articles TEXT NOT NULL DEFAULT '[]',
    existing_alternatives TEXT NOT NULL DEFAULT '',
    required_technology TEXT NOT NULL DEFAULT '',
    operational_difficulty TEXT NOT NULL DEFAULT 'Medium',
    is_bookmarked INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    dedup_key TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS regulatory_updates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    authority TEXT NOT NULL,
    title TEXT NOT NULL,
    announcement_date TEXT NOT NULL DEFAULT '',
    effective_date TEXT NOT NULL DEFAULT 'Not specified',
    category TEXT NOT NULL DEFAULT 'Indian Regulatory Intelligence',
    official_url TEXT NOT NULL UNIQUE,
    verified_status TEXT NOT NULL DEFAULT 'Official Notification',
    affected_business_area TEXT NOT NULL DEFAULT '',
    ai_explanation TEXT NOT NULL DEFAULT '',
    article_id INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    notification_type TEXT NOT NULL DEFAULT 'immediate',
    priority TEXT NOT NULL DEFAULT 'default',
    title TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    importance_score INTEGER NOT NULL DEFAULT 0,
    source_url TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL,
    sent_at TEXT,
    delivery_status TEXT NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type TEXT NOT NULL,
    report_date TEXT NOT NULL,
    report_content TEXT NOT NULL,
    report_data TEXT NOT NULL DEFAULT '{}',
    sent_via_ntfy INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE(report_type, report_date)
);

CREATE TABLE IF NOT EXISTS source_registry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL UNIQUE,
    source_url TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'rss',
    polling_interval INTEGER NOT NULL DEFAULT 30,
    reliability_rating INTEGER NOT NULL DEFAULT 10,
    enabled INTEGER NOT NULL DEFAULT 1,
    category_hint TEXT NOT NULL DEFAULT 'Accounting Industry Intelligence',
    country_hint TEXT NOT NULL DEFAULT 'Global',
    last_polled_at TEXT,
    last_success_at TEXT,
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    last_error TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS system_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    component TEXT NOT NULL,
    status TEXT NOT NULL,
    error_message TEXT NOT NULL DEFAULT '',
    details TEXT NOT NULL DEFAULT '{}',
    timestamp TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_quota_state (
    provider TEXT PRIMARY KEY,
    requests_today INTEGER NOT NULL DEFAULT 0,
    failures_today INTEGER NOT NULL DEFAULT 0,
    quota_exhausted_until TEXT,
    last_error TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dashboard_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_loads(raw: Any, default: Any) -> Any:
    if isinstance(raw, (list, dict)):
        return raw
    if not raw:
        return default
    try:
        return json.loads(str(raw))
    except Exception:
        return default


class SQLiteStore:
    """Local SQLite storage backend with exact parity to the Supabase schema."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.executescript(SQLITE_SCHEMA)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=20.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # --- Settings ---
    def get_settings(self) -> dict[str, str]:
        with self.connection() as conn:
            rows = conn.execute("SELECT key, value FROM dashboard_settings").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def save_settings(self, items: dict[str, str]) -> None:
        if not items:
            return
        now = utc_now_iso()
        with self.connection() as conn:
            conn.executemany(
                """
                INSERT INTO dashboard_settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                [(k, v, now) for k, v in items.items()],
            )

    # --- Seed / Registry ---
    def seed_competitors(self, competitors: list[dict[str, str]]) -> None:
        now = utc_now_iso()
        with self.connection() as conn:
            for c in competitors:
                conn.execute(
                    """
                    INSERT INTO competitors (company_name, website, category, description, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(company_name) DO UPDATE SET
                        website = excluded.website,
                        category = excluded.category,
                        description = excluded.description
                    """,
                    (c["company_name"], c.get("website", ""), c.get("category", "Accounting Software"), c.get("description", ""), now),
                )

    def sync_source_registry(self, sources: list[dict[str, Any]]) -> None:
        with self.connection() as conn:
            for s in sources:
                conn.execute(
                    """
                    INSERT INTO source_registry (
                        source_name, source_url, source_type, polling_interval,
                        reliability_rating, enabled, category_hint, country_hint
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(source_name) DO UPDATE SET
                        source_url = excluded.source_url,
                        source_type = excluded.source_type,
                        polling_interval = excluded.polling_interval,
                        reliability_rating = excluded.reliability_rating,
                        category_hint = excluded.category_hint,
                        country_hint = excluded.country_hint
                    """,
                    (
                        s["source_name"],
                        s["source_url"],
                        s["source_type"],
                        int(s.get("polling_interval", 30)),
                        int(s.get("reliability_rating", 10)),
                        1 if s.get("enabled", True) else 0,
                        s.get("category_hint", "Accounting Industry Intelligence"),
                        s.get("country_hint", "Global"),
                    ),
                )

    def get_sources_due_for_polling(self, source_type: str | None = None, force: bool = False) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        with self.connection() as conn:
            sql = "SELECT * FROM source_registry WHERE enabled = 1"
            params: list[Any] = []
            if source_type:
                sql += " AND source_type = ?"
                params.append(source_type)
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        if force:
            return rows
        due: list[dict[str, Any]] = []
        for r in rows:
            last = r.get("last_polled_at")
            if not last:
                due.append(r)
                continue
            try:
                last_dt = datetime.fromisoformat(last.replace("Z", "+00:00"))
                if (now - last_dt).total_seconds() >= max(5, int(r.get("polling_interval", 30)) - 2) * 60:
                    due.append(r)
            except ValueError:
                due.append(r)
        return due

    def update_source_poll_status(self, source_name: str, *, success: bool, error: str = "") -> None:
        now = utc_now_iso()
        with self.connection() as conn:
            row = conn.execute(
                "SELECT consecutive_failures FROM source_registry WHERE source_name = ?",
                (source_name,),
            ).fetchone()
            fails = 0 if success else (int(row["consecutive_failures"]) + 1 if row else 1)
            conn.execute(
                """
                UPDATE source_registry
                SET last_polled_at = ?,
                    last_success_at = CASE WHEN ? = 1 THEN ? ELSE last_success_at END,
                    consecutive_failures = ?,
                    last_error = ?
                WHERE source_name = ?
                """,
                (now, 1 if success else 0, now, fails, error[:400], source_name),
            )

    def get_source_registry(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM source_registry ORDER BY source_name ASC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["enabled"] = bool(d["enabled"])
                out.append(d)
            return out

    # --- Articles ---
    def get_article_by_canonical_url(self, canonical_url: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            r = conn.execute("SELECT * FROM articles WHERE canonical_url = ?", (canonical_url,)).fetchone()
            return self._hydrate_article(dict(r)) if r else None

    def get_article_by_content_hash(self, content_hash: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            r = conn.execute("SELECT * FROM articles WHERE content_hash = ? LIMIT 1", (content_hash,)).fetchone()
            return self._hydrate_article(dict(r)) if r else None

    def get_recent_articles(self, hours: int = 96, limit: int = 250) -> list[dict[str, Any]]:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM articles WHERE collected_at >= ? ORDER BY published_at DESC LIMIT ?",
                (cutoff, limit),
            ).fetchall()
            return [self._hydrate_article(dict(r)) for r in rows]

    def insert_article(self, data: dict[str, Any]) -> tuple[int, bool]:
        with self.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM articles WHERE canonical_url = ?",
                (data["canonical_url"],),
            ).fetchone()
            if existing:
                return int(existing["id"]), False
            cur = conn.execute(
                """
                INSERT INTO articles (
                    title, url, canonical_url, source, source_type, published_at, collected_at,
                    country, category, content_summary, content_hash, company_mentions,
                    relevance_level, credibility_score, is_duplicate, duplicate_of_id, event_cluster_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["title"],
                    data["url"],
                    data["canonical_url"],
                    data["source"],
                    data.get("source_type", "rss"),
                    data["published_at"],
                    data.get("collected_at", utc_now_iso()),
                    data.get("country", "Global"),
                    data.get("category", "Accounting Industry Intelligence"),
                    data.get("content_summary", ""),
                    data["content_hash"],
                    json.dumps(data.get("company_mentions", [])),
                    data.get("relevance_level", "Moderately relevant"),
                    int(data.get("credibility_score", 9)),
                    1 if data.get("is_duplicate") else 0,
                    data.get("duplicate_of_id"),
                    data.get("event_cluster_id", ""),
                ),
            )
            return int(cur.lastrowid), True

    def get_articles_needing_analysis(
        self,
        include_queued_upgrade: bool = False,
        limit: int = 25,
        upgrade_limit: int = 5,
    ) -> list[dict[str, Any]]:
        with self.connection() as conn:
            fresh_rows = conn.execute(
                """
                SELECT a.*, 0 AS _is_queued_upgrade FROM articles a
                LEFT JOIN ai_analysis ai ON ai.article_id = a.id
                WHERE a.is_duplicate = 0 AND ai.id IS NULL
                ORDER BY a.collected_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
            out = [self._hydrate_article(dict(r)) for r in fresh_rows]
            for item in out:
                item["_is_queued_upgrade"] = False
            if include_queued_upgrade and upgrade_limit > 0:
                q_rows = conn.execute(
                    """
                    SELECT a.* FROM articles a
                    JOIN ai_analysis ai ON ai.article_id = a.id
                    WHERE a.is_duplicate = 0 AND ai.is_queued_for_llm = 1
                    ORDER BY a.collected_at DESC LIMIT ?
                    """,
                    (upgrade_limit,),
                ).fetchall()
                for r in q_rows:
                    d = self._hydrate_article(dict(r))
                    d["_is_queued_upgrade"] = True
                    out.append(d)
            return out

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
        where = ["a.is_duplicate = 0"]
        params: list[Any] = []
        if category and category.lower() != "all":
            where.append("LOWER(a.category) = LOWER(?)")
            params.append(category)
        if country and country.lower() != "all":
            where.append("LOWER(a.country) = LOWER(?)")
            params.append(country)
        if company and company.lower() != "all":
            where.append("LOWER(a.company_mentions) LIKE LOWER(?)")
            params.append(f"%{company}%")
        if source and source.lower() != "all":
            where.append("LOWER(a.source) LIKE LOWER(?)")
            params.append(f"%{source}%")
        if date_from:
            where.append("a.published_at >= ?")
            params.append(date_from)
        if date_to:
            where.append("a.published_at <= ?")
            params.append(f"{date_to}T23:59:59" if len(date_to) == 10 else date_to)
        if min_importance is not None:
            where.append("COALESCE(ai.importance_score, 0) >= ?")
            params.append(int(min_importance))
        if relevance and relevance.lower() != "all":
            where.append("LOWER(a.relevance_level) = LOWER(?)")
            params.append(relevance)
        if search:
            where.append("(LOWER(a.title) LIKE LOWER(?) OR LOWER(a.content_summary) LIKE LOWER(?) OR LOWER(COALESCE(ai.summary,'')) LIKE LOWER(?))")
            term = f"%{search}%"
            params.extend([term, term, term])

        sql = f"""
            SELECT a.*, ai.relevance_score, ai.importance_score, ai.summary AS ai_summary,
                   ai.key_development, ai.business_impact, ai.confidence, ai.evidence,
                   ai.analysis_timestamp, ai.what_happened, ai.who_involved, ai.where_happened,
                   ai.why_important, ai.industry_effect, ai.our_business_meaning,
                   ai.facts_vs_inference, ai.score_breakdown, ai.analysis_mode, ai.provider, ai.model
            FROM articles a
            LEFT JOIN ai_analysis ai ON ai.article_id = a.id
            WHERE {' AND '.join(where)}
            ORDER BY a.published_at DESC, a.id DESC
            LIMIT ? OFFSET ?
        """
        with self.connection() as conn:
            rows = conn.execute(sql, [*params, limit, offset]).fetchall()
            out = []
            for r in rows:
                d = self._hydrate_article(dict(r))
                d["score_breakdown"] = _json_loads(d.get("score_breakdown"), {})
                out.append(d)
            return out

    # --- AI Analysis ---
    def upsert_analysis(self, data: dict[str, Any]) -> int:
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO ai_analysis (
                    article_id, relevance_score, importance_score, summary, key_development,
                    business_impact, confidence, evidence, analysis_timestamp,
                    what_happened, who_involved, where_happened, why_important,
                    industry_effect, our_business_meaning, facts_vs_inference,
                    score_breakdown, analysis_mode, provider, model, is_queued_for_llm
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(article_id) DO UPDATE SET
                    relevance_score = excluded.relevance_score,
                    importance_score = excluded.importance_score,
                    summary = excluded.summary,
                    key_development = excluded.key_development,
                    business_impact = excluded.business_impact,
                    confidence = excluded.confidence,
                    evidence = excluded.evidence,
                    analysis_timestamp = excluded.analysis_timestamp,
                    what_happened = excluded.what_happened,
                    who_involved = excluded.who_involved,
                    where_happened = excluded.where_happened,
                    why_important = excluded.why_important,
                    industry_effect = excluded.industry_effect,
                    our_business_meaning = excluded.our_business_meaning,
                    facts_vs_inference = excluded.facts_vs_inference,
                    score_breakdown = excluded.score_breakdown,
                    analysis_mode = excluded.analysis_mode,
                    provider = excluded.provider,
                    model = excluded.model,
                    is_queued_for_llm = excluded.is_queued_for_llm
                """,
                (
                    int(data["article_id"]),
                    int(data.get("relevance_score", 0)),
                    int(data.get("importance_score", 0)),
                    data["summary"],
                    data.get("key_development", ""),
                    data.get("business_impact", ""),
                    int(data.get("confidence", 50)),
                    data.get("evidence", ""),
                    data.get("analysis_timestamp", utc_now_iso()),
                    data.get("what_happened", ""),
                    data.get("who_involved", ""),
                    data.get("where_happened", ""),
                    data.get("why_important", ""),
                    data.get("industry_effect", ""),
                    data.get("our_business_meaning", ""),
                    data.get("facts_vs_inference", ""),
                    json.dumps(data.get("score_breakdown", {})),
                    data.get("analysis_mode", "rule_based"),
                    data.get("provider", "rule_based"),
                    data.get("model", "deterministic-v1"),
                    1 if data.get("is_queued_for_llm") else 0,
                ),
            )
            return int(cur.lastrowid)

    # --- Competitors & Updates ---
    def get_competitors(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM competitors ORDER BY company_name ASC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["known_capabilities"] = _json_loads(d.get("known_capabilities"), [])
                out.append(d)
            return out

    def upsert_competitor_update(self, data: dict[str, Any]) -> int:
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO competitor_updates (
                    competitor_id, article_id, update_type, description, detected_at,
                    what_changed, why_introduced, benefiting_customers,
                    competitive_advantage, service_impact, differentiation_opportunity, source_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(competitor_id, article_id) DO UPDATE SET
                    update_type = excluded.update_type,
                    description = excluded.description,
                    what_changed = excluded.what_changed,
                    why_introduced = excluded.why_introduced,
                    benefiting_customers = excluded.benefiting_customers,
                    competitive_advantage = excluded.competitive_advantage,
                    service_impact = excluded.service_impact,
                    differentiation_opportunity = excluded.differentiation_opportunity
                """,
                (
                    int(data["competitor_id"]),
                    data.get("article_id"),
                    data.get("update_type", "Product Update"),
                    data["description"],
                    data.get("detected_at", utc_now_iso()),
                    data.get("what_changed", ""),
                    data.get("why_introduced", ""),
                    data.get("benefiting_customers", ""),
                    data.get("competitive_advantage", ""),
                    data.get("service_impact", ""),
                    data.get("differentiation_opportunity", ""),
                    data.get("source_url", ""),
                ),
            )
            return int(cur.lastrowid)

    def get_competitor_updates(self, competitor_id: int | None = None, limit: int = 100) -> list[dict[str, Any]]:
        with self.connection() as conn:
            if competitor_id:
                rows = conn.execute(
                    """
                    SELECT cu.*, c.company_name, c.category AS company_category
                    FROM competitor_updates cu
                    JOIN competitors c ON c.id = cu.competitor_id
                    WHERE cu.competitor_id = ?
                    ORDER BY cu.detected_at DESC LIMIT ?
                    """,
                    (competitor_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT cu.*, c.company_name, c.category AS company_category
                    FROM competitor_updates cu
                    JOIN competitors c ON c.id = cu.competitor_id
                    ORDER BY cu.detected_at DESC LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    # --- Opportunities ---
    def upsert_opportunity(self, data: dict[str, Any]) -> int:
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO opportunities (
                    title, problem, target_customer, potential_solution, demand_evidence,
                    competition_level, feasibility, relevance_score, source_articles,
                    existing_alternatives, required_technology, operational_difficulty,
                    is_bookmarked, notes, dedup_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(dedup_key) DO UPDATE SET
                    demand_evidence = excluded.demand_evidence,
                    relevance_score = MAX(opportunities.relevance_score, excluded.relevance_score),
                    source_articles = excluded.source_articles
                """,
                (
                    data["title"],
                    data["problem"],
                    data.get("target_customer", "SMEs"),
                    data["potential_solution"],
                    data.get("demand_evidence", ""),
                    data.get("competition_level", "Medium"),
                    data.get("feasibility", "Medium"),
                    int(data.get("relevance_score", 60)),
                    json.dumps(data.get("source_articles", [])),
                    data.get("existing_alternatives", ""),
                    data.get("required_technology", ""),
                    data.get("operational_difficulty", "Medium"),
                    1 if data.get("is_bookmarked") else 0,
                    data.get("notes", ""),
                    data["dedup_key"],
                    data.get("created_at", utc_now_iso()),
                ),
            )
            return int(cur.lastrowid)

    def get_opportunities(self, bookmarked_only: bool = False, limit: int = 100) -> list[dict[str, Any]]:
        with self.connection() as conn:
            sql = "SELECT * FROM opportunities"
            if bookmarked_only:
                sql += " WHERE is_bookmarked = 1"
            sql += " ORDER BY is_bookmarked DESC, relevance_score DESC, created_at DESC LIMIT ?"
            rows = conn.execute(sql, (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["source_articles"] = _json_loads(d.get("source_articles"), [])
                d["is_bookmarked"] = bool(d["is_bookmarked"])
                out.append(d)
            return out

    def toggle_opportunity_bookmark(self, opportunity_id: int, bookmarked: bool, notes: str | None = None) -> dict[str, Any] | None:
        with self.connection() as conn:
            if notes is not None:
                conn.execute(
                    "UPDATE opportunities SET is_bookmarked = ?, notes = ? WHERE id = ?",
                    (1 if bookmarked else 0, notes, opportunity_id),
                )
            else:
                conn.execute(
                    "UPDATE opportunities SET is_bookmarked = ? WHERE id = ?",
                    (1 if bookmarked else 0, opportunity_id),
                )
            row = conn.execute("SELECT * FROM opportunities WHERE id = ?", (opportunity_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["source_articles"] = _json_loads(d.get("source_articles"), [])
            d["is_bookmarked"] = bool(d["is_bookmarked"])
            return d

    # --- Regulatory Updates ---
    def upsert_regulatory_update(self, data: dict[str, Any]) -> int:
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO regulatory_updates (
                    authority, title, announcement_date, effective_date, category,
                    official_url, verified_status, affected_business_area, ai_explanation,
                    article_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(official_url) DO UPDATE SET
                    verified_status = excluded.verified_status,
                    affected_business_area = excluded.affected_business_area,
                    ai_explanation = excluded.ai_explanation
                """,
                (
                    data["authority"],
                    data["title"],
                    data.get("announcement_date", ""),
                    data.get("effective_date", "Not specified"),
                    data.get("category", "Indian Regulatory Intelligence"),
                    data["official_url"],
                    data.get("verified_status", "Official Notification"),
                    data.get("affected_business_area", ""),
                    data.get("ai_explanation", ""),
                    data.get("article_id"),
                    data.get("created_at", utc_now_iso()),
                ),
            )
            return int(cur.lastrowid)

    def get_regulatory_updates(self, authority: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        with self.connection() as conn:
            if authority and authority.lower() != "all":
                rows = conn.execute(
                    "SELECT * FROM regulatory_updates WHERE LOWER(authority) = LOWER(?) ORDER BY created_at DESC LIMIT ?",
                    (authority, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM regulatory_updates ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    # --- Notifications ---
    def has_recent_cluster_notification(self, cluster_id: str, hours: int = 24, current_score: int = 0) -> bool:
        if not cluster_id:
            return False
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT MAX(n.importance_score) AS max_score
                FROM notifications n
                JOIN articles a ON a.id = n.article_id
                WHERE a.event_cluster_id = ? AND n.created_at >= ?
                  AND n.delivery_status IN ('sent', 'pending', 'skipped_no_topic')
                """,
                (cluster_id, cutoff),
            ).fetchone()
            if not row or row["max_score"] is None:
                return False
            return current_score < int(row["max_score"]) + 12

    def create_notification(self, data: dict[str, Any]) -> int:
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO notifications (
                    article_id, notification_type, priority, title, category,
                    importance_score, source_url, message, sent_at, delivery_status,
                    retry_count, error_message, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data.get("article_id"),
                    data.get("notification_type", "immediate"),
                    data.get("priority", "default"),
                    data.get("title", ""),
                    data.get("category", ""),
                    int(data.get("importance_score", 0)),
                    data.get("source_url", ""),
                    data["message"],
                    data.get("sent_at"),
                    data.get("delivery_status", "pending"),
                    int(data.get("retry_count", 0)),
                    data.get("error_message", ""),
                    data.get("created_at", utc_now_iso()),
                ),
            )
            return int(cur.lastrowid)

    def update_notification_status(
        self,
        notif_id: int,
        delivery_status: str,
        *,
        sent_at: str | None = None,
        retry_count: int | None = None,
        error_message: str = "",
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                UPDATE notifications
                SET delivery_status = ?,
                    sent_at = COALESCE(?, sent_at),
                    retry_count = COALESCE(?, retry_count),
                    error_message = ?
                WHERE id = ?
                """,
                (delivery_status, sent_at, retry_count, error_message, notif_id),
            )

    def get_failed_notifications(self, max_retries: int = 4) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE delivery_status IN ('failed','pending') AND retry_count < ? ORDER BY created_at ASC LIMIT 20",
                (max_retries,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_notifications(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM notifications ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    # --- Reports ---
    def upsert_report(
        self,
        report_type: str,
        report_date: str,
        report_content: str,
        report_data: dict[str, Any],
        sent_via_ntfy: bool = False,
    ) -> int:
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO reports (report_type, report_date, report_content, report_data, sent_via_ntfy, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(report_type, report_date) DO UPDATE SET
                    report_content = excluded.report_content,
                    report_data = excluded.report_data,
                    sent_via_ntfy = MAX(reports.sent_via_ntfy, excluded.sent_via_ntfy),
                    created_at = excluded.created_at
                """,
                (report_type, report_date, report_content, json.dumps(report_data), 1 if sent_via_ntfy else 0, utc_now_iso()),
            )
            return int(cur.lastrowid)

    def get_reports(self, report_type: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
        with self.connection() as conn:
            if report_type and report_type.lower() != "all":
                rows = conn.execute(
                    "SELECT * FROM reports WHERE report_type = ? ORDER BY report_date DESC, created_at DESC LIMIT ?",
                    (report_type, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM reports ORDER BY report_date DESC, created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["report_data"] = _json_loads(d.get("report_data"), {})
            d["sent_via_ntfy"] = bool(d["sent_via_ntfy"])
            out.append(d)
        return out

    # --- Logs & Quota ---
    def log_event(self, component: str, status: str, error_message: str = "", details: dict[str, Any] | None = None) -> None:
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO system_logs (component, status, error_message, details, timestamp) VALUES (?, ?, ?, ?, ?)",
                (component, status, error_message, json.dumps(details or {}), utc_now_iso()),
            )

    def get_system_logs(self, limit: int = 60) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM system_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["details"] = _json_loads(d.get("details"), {})
                out.append(d)
            return out

    def record_api_usage(self, provider: str, *, success: bool, cooldown_minutes: int | None = None, error: str = "") -> None:
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat()
        until = (now_dt + timedelta(minutes=cooldown_minutes)).isoformat() if cooldown_minutes else None
        with self.connection() as conn:
            existing = conn.execute("SELECT requests_today, failures_today, updated_at FROM api_quota_state WHERE provider = ?", (provider,)).fetchone()
            req = int(existing["requests_today"]) if existing and str(existing["updated_at"]).startswith(now_dt.date().isoformat()) else 0
            fail = int(existing["failures_today"]) if existing and str(existing["updated_at"]).startswith(now_dt.date().isoformat()) else 0
            req += 1
            if not success:
                fail += 1
            conn.execute(
                """
                INSERT INTO api_quota_state (provider, requests_today, failures_today, quota_exhausted_until, last_error, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider) DO UPDATE SET
                    requests_today = excluded.requests_today,
                    failures_today = excluded.failures_today,
                    quota_exhausted_until = CASE WHEN excluded.quota_exhausted_until IS NOT NULL THEN excluded.quota_exhausted_until WHEN ? = 1 THEN NULL ELSE api_quota_state.quota_exhausted_until END,
                    last_error = excluded.last_error,
                    updated_at = excluded.updated_at
                """,
                (provider, req, fail, until, error[:400], now, 1 if success else 0),
            )

    def get_api_quota_states(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM api_quota_state").fetchall()]

    @staticmethod
    def _hydrate_article(row: dict[str, Any]) -> dict[str, Any]:
        row["company_mentions"] = _json_loads(row.get("company_mentions"), [])
        row["is_duplicate"] = bool(row.get("is_duplicate", 0))
        return row
