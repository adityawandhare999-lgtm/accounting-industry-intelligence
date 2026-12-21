-- ==============================================================================
-- Lock down Accounting Intelligence tables strictly to authenticated owner only.
-- Revokes ALL public/anon Data API read and write access.
-- Backend GitHub Actions uses secret/service_role key (bypasses RLS).
-- ==============================================================================

-- 1. Drop all anon policies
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
    END LOOP;
END $$;

DROP POLICY IF EXISTS "Allow anon bookmark opportunities" ON public.opportunities;
DROP POLICY IF EXISTS "Allow anon insert dashboard_settings" ON public.dashboard_settings;
DROP POLICY IF EXISTS "Allow anon update dashboard_settings" ON public.dashboard_settings;

-- 2. Revoke anon privileges on all public tables
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon;

-- 3. Grant authenticated read & controlled bookmark/settings write policies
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
        EXECUTE format('DROP POLICY IF EXISTS "Allow authenticated read %I" ON public.%I;', tbl, tbl);
        EXECUTE format(
            'CREATE POLICY "Allow authenticated read %I" ON public.%I FOR SELECT TO authenticated USING ((select auth.uid()) IS NOT NULL);',
            tbl, tbl
        );
    END LOOP;
END $$;

DROP POLICY IF EXISTS "Allow authenticated bookmark opportunities" ON public.opportunities;
CREATE POLICY "Allow authenticated bookmark opportunities"
    ON public.opportunities FOR UPDATE TO authenticated
    USING ((select auth.uid()) IS NOT NULL)
    WITH CHECK ((select auth.uid()) IS NOT NULL);

DROP POLICY IF EXISTS "Allow authenticated insert dashboard_settings" ON public.dashboard_settings;
CREATE POLICY "Allow authenticated insert dashboard_settings"
    ON public.dashboard_settings FOR INSERT TO authenticated
    WITH CHECK ((select auth.uid()) IS NOT NULL);

DROP POLICY IF EXISTS "Allow authenticated update dashboard_settings" ON public.dashboard_settings;
CREATE POLICY "Allow authenticated update dashboard_settings"
    ON public.dashboard_settings FOR UPDATE TO authenticated
    USING ((select auth.uid()) IS NOT NULL)
    WITH CHECK ((select auth.uid()) IS NOT NULL);

GRANT USAGE ON SCHEMA public TO authenticated;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO authenticated;
GRANT UPDATE (is_bookmarked, notes) ON public.opportunities TO authenticated;
GRANT INSERT, UPDATE ON public.dashboard_settings TO authenticated;
