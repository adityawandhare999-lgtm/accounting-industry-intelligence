-- ==============================================================================
-- Accounting Industry Intelligence — Supabase PostgreSQL Schema & RLS
-- Run this migration once in your Supabase SQL Editor (or via Supabase CLI).
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Articles
CREATE TABLE IF NOT EXISTS public.articles (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    canonical_url TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'rss',
    published_at TIMESTAMPTZ NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    country TEXT NOT NULL DEFAULT 'Global',
    category TEXT NOT NULL DEFAULT 'Accounting Industry Intelligence',
    content_summary TEXT NOT NULL DEFAULT '',
    content_hash TEXT NOT NULL,
    company_mentions JSONB NOT NULL DEFAULT '[]'::jsonb,
    relevance_level TEXT NOT NULL DEFAULT 'Moderately relevant',
    credibility_score INTEGER NOT NULL DEFAULT 9,
    is_duplicate BOOLEAN NOT NULL DEFAULT FALSE,
    duplicate_of_id BIGINT REFERENCES public.articles(id) ON DELETE SET NULL,
    event_cluster_id TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_articles_published_at ON public.articles(published_at DESC);
CREATE INDEX IF NOT EXISTS idx_articles_collected_at ON public.articles(collected_at DESC);
CREATE INDEX IF NOT EXISTS idx_articles_category ON public.articles(category);
CREATE INDEX IF NOT EXISTS idx_articles_country ON public.articles(country);
CREATE INDEX IF NOT EXISTS idx_articles_content_hash ON public.articles(content_hash);
CREATE INDEX IF NOT EXISTS idx_articles_duplicate_of ON public.articles(duplicate_of_id) WHERE duplicate_of_id IS NOT NULL;

-- 2. AI Analysis
CREATE TABLE IF NOT EXISTS public.ai_analysis (
    id BIGSERIAL PRIMARY KEY,
    article_id BIGINT NOT NULL UNIQUE REFERENCES public.articles(id) ON DELETE CASCADE,
    relevance_score INTEGER NOT NULL DEFAULT 0 CHECK (relevance_score BETWEEN 0 AND 100),
    importance_score INTEGER NOT NULL DEFAULT 0 CHECK (importance_score BETWEEN 0 AND 100),
    summary TEXT NOT NULL,
    key_development TEXT NOT NULL DEFAULT '',
    business_impact TEXT NOT NULL DEFAULT '',
    confidence INTEGER NOT NULL DEFAULT 50 CHECK (confidence BETWEEN 0 AND 100),
    evidence TEXT NOT NULL DEFAULT '',
    analysis_timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    what_happened TEXT NOT NULL DEFAULT '',
    who_involved TEXT NOT NULL DEFAULT '',
    where_happened TEXT NOT NULL DEFAULT '',
    why_important TEXT NOT NULL DEFAULT '',
    industry_effect TEXT NOT NULL DEFAULT '',
    our_business_meaning TEXT NOT NULL DEFAULT '',
    facts_vs_inference TEXT NOT NULL DEFAULT '',
    score_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    analysis_mode TEXT NOT NULL DEFAULT 'rule_based',
    provider TEXT NOT NULL DEFAULT 'rule_based',
    model TEXT NOT NULL DEFAULT 'deterministic-v1',
    is_queued_for_llm BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_ai_analysis_importance ON public.ai_analysis(importance_score DESC);
CREATE INDEX IF NOT EXISTS idx_ai_analysis_queued ON public.ai_analysis(is_queued_for_llm) WHERE is_queued_for_llm = TRUE;

-- 3. Competitors
CREATE TABLE IF NOT EXISTS public.competitors (
    id BIGSERIAL PRIMARY KEY,
    company_name TEXT NOT NULL UNIQUE,
    website TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Accounting Software',
    description TEXT NOT NULL DEFAULT '',
    target_customers TEXT NOT NULL DEFAULT '',
    service_offerings TEXT NOT NULL DEFAULT '',
    verified_pricing_notes TEXT NOT NULL DEFAULT 'Pricing verified only from official linked disclosures.',
    known_capabilities JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Competitor Updates
CREATE TABLE IF NOT EXISTS public.competitor_updates (
    id BIGSERIAL PRIMARY KEY,
    competitor_id BIGINT NOT NULL REFERENCES public.competitors(id) ON DELETE CASCADE,
    article_id BIGINT REFERENCES public.articles(id) ON DELETE SET NULL,
    update_type TEXT NOT NULL DEFAULT 'Product Update',
    description TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    what_changed TEXT NOT NULL DEFAULT '',
    why_introduced TEXT NOT NULL DEFAULT '',
    benefiting_customers TEXT NOT NULL DEFAULT '',
    competitive_advantage TEXT NOT NULL DEFAULT '',
    service_impact TEXT NOT NULL DEFAULT '',
    differentiation_opportunity TEXT NOT NULL DEFAULT '',
    source_url TEXT NOT NULL DEFAULT '',
    UNIQUE(competitor_id, article_id)
);

CREATE INDEX IF NOT EXISTS idx_competitor_updates_detected ON public.competitor_updates(detected_at DESC);
CREATE INDEX IF NOT EXISTS idx_competitor_updates_article_id ON public.competitor_updates(article_id) WHERE article_id IS NOT NULL;

-- 5. Business Opportunities
CREATE TABLE IF NOT EXISTS public.opportunities (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    problem TEXT NOT NULL,
    target_customer TEXT NOT NULL DEFAULT 'SMEs',
    potential_solution TEXT NOT NULL,
    demand_evidence TEXT NOT NULL DEFAULT '',
    competition_level TEXT NOT NULL DEFAULT 'Medium',
    feasibility TEXT NOT NULL DEFAULT 'Medium',
    relevance_score INTEGER NOT NULL DEFAULT 0 CHECK (relevance_score BETWEEN 0 AND 100),
    source_articles JSONB NOT NULL DEFAULT '[]'::jsonb,
    existing_alternatives TEXT NOT NULL DEFAULT '',
    required_technology TEXT NOT NULL DEFAULT '',
    operational_difficulty TEXT NOT NULL DEFAULT 'Medium',
    is_bookmarked BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT NOT NULL DEFAULT '',
    dedup_key TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_opportunities_score ON public.opportunities(relevance_score DESC);
CREATE INDEX IF NOT EXISTS idx_opportunities_bookmarked ON public.opportunities(is_bookmarked);

-- 6. Indian & Global Regulatory Updates
CREATE TABLE IF NOT EXISTS public.regulatory_updates (
    id BIGSERIAL PRIMARY KEY,
    authority TEXT NOT NULL,
    title TEXT NOT NULL,
    announcement_date TEXT NOT NULL DEFAULT '',
    effective_date TEXT NOT NULL DEFAULT 'Not specified',
    category TEXT NOT NULL DEFAULT 'Indian Regulatory Intelligence',
    official_url TEXT NOT NULL UNIQUE,
    verified_status TEXT NOT NULL DEFAULT 'Official Notification',
    affected_business_area TEXT NOT NULL DEFAULT '',
    ai_explanation TEXT NOT NULL DEFAULT '',
    article_id BIGINT REFERENCES public.articles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_regulatory_authority ON public.regulatory_updates(authority);
CREATE INDEX IF NOT EXISTS idx_regulatory_created ON public.regulatory_updates(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_regulatory_article_id ON public.regulatory_updates(article_id) WHERE article_id IS NOT NULL;

-- 7. Notifications (ntfy log — never stores private topics or tokens)
CREATE TABLE IF NOT EXISTS public.notifications (
    id BIGSERIAL PRIMARY KEY,
    article_id BIGINT REFERENCES public.articles(id) ON DELETE SET NULL,
    notification_type TEXT NOT NULL DEFAULT 'immediate',
    priority TEXT NOT NULL DEFAULT 'default',
    title TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    importance_score INTEGER NOT NULL DEFAULT 0,
    source_url TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL,
    sent_at TIMESTAMPTZ,
    delivery_status TEXT NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_status ON public.notifications(delivery_status);
CREATE INDEX IF NOT EXISTS idx_notifications_created ON public.notifications(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_notifications_article_id ON public.notifications(article_id) WHERE article_id IS NOT NULL;

-- 8. Reports (Daily & Weekly)
CREATE TABLE IF NOT EXISTS public.reports (
    id BIGSERIAL PRIMARY KEY,
    report_type TEXT NOT NULL,
    report_date TEXT NOT NULL,
    report_content TEXT NOT NULL,
    report_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    sent_via_ntfy BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(report_type, report_date)
);

CREATE INDEX IF NOT EXISTS idx_reports_date ON public.reports(report_date DESC);

-- 9. Source Registry
CREATE TABLE IF NOT EXISTS public.source_registry (
    id BIGSERIAL PRIMARY KEY,
    source_name TEXT NOT NULL UNIQUE,
    source_url TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'rss',
    polling_interval INTEGER NOT NULL DEFAULT 30,
    reliability_rating INTEGER NOT NULL DEFAULT 10,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    category_hint TEXT NOT NULL DEFAULT 'Accounting Industry Intelligence',
    country_hint TEXT NOT NULL DEFAULT 'Global',
    last_polled_at TIMESTAMPTZ,
    last_success_at TIMESTAMPTZ,
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    last_error TEXT NOT NULL DEFAULT ''
);

-- 10. System Logs
CREATE TABLE IF NOT EXISTS public.system_logs (
    id BIGSERIAL PRIMARY KEY,
    component TEXT NOT NULL,
    status TEXT NOT NULL,
    error_message TEXT NOT NULL DEFAULT '',
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_system_logs_ts ON public.system_logs(timestamp DESC);

-- 11. Operational Support Tables (API Quota & Dashboard Preferences)
CREATE TABLE IF NOT EXISTS public.api_quota_state (
    provider TEXT PRIMARY KEY,
    requests_today INTEGER NOT NULL DEFAULT 0,
    failures_today INTEGER NOT NULL DEFAULT 0,
    quota_exhausted_until TIMESTAMPTZ,
    last_error TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.dashboard_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ==============================================================================
-- Row Level Security (RLS) Policies
-- - Backend GitHub Actions uses SUPABASE_SERVICE_ROLE_KEY (bypasses RLS).
-- - Static GitHub Pages frontend uses anon key for read-only dashboard views
--   plus safe opportunity bookmarking & non-secret dashboard preferences.
-- ==============================================================================

ALTER TABLE public.articles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_analysis ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.competitors ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.competitor_updates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.regulatory_updates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.source_registry ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.system_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.api_quota_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.dashboard_settings ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'articles', 'ai_analysis', 'competitors', 'competitor_updates',
        'opportunities', 'regulatory_updates', 'notifications', 'reports',
        'source_registry', 'system_logs', 'api_quota_state', 'dashboard_settings'
    ]
    LOOP
        EXECUTE format('DROP POLICY IF EXISTS "Allow anon read %I" ON public.%I;', tbl, tbl);
        EXECUTE format('CREATE POLICY "Allow anon read %I" ON public.%I FOR SELECT TO anon USING (true);', tbl, tbl);
    END LOOP;
END $$;

-- Allow bookmarking opportunities from static GitHub Pages dashboard (or restrict to FastAPI if preferred)
DROP POLICY IF EXISTS "Allow anon bookmark opportunities" ON public.opportunities;
CREATE POLICY "Allow anon bookmark opportunities"
    ON public.opportunities FOR UPDATE TO anon
    USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "Allow anon upsert dashboard_settings" ON public.dashboard_settings;
DROP POLICY IF EXISTS "Allow anon insert dashboard_settings" ON public.dashboard_settings;
DROP POLICY IF EXISTS "Allow anon update dashboard_settings" ON public.dashboard_settings;
CREATE POLICY "Allow anon insert dashboard_settings"
    ON public.dashboard_settings FOR INSERT TO anon
    WITH CHECK (true);
CREATE POLICY "Allow anon update dashboard_settings"
    ON public.dashboard_settings FOR UPDATE TO anon
    USING (true) WITH CHECK (true);

GRANT USAGE ON SCHEMA public TO anon, authenticated;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO anon, authenticated;
GRANT UPDATE (is_bookmarked, notes) ON public.opportunities TO anon, authenticated;
GRANT INSERT, UPDATE ON public.dashboard_settings TO anon, authenticated;
