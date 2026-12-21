import { createClient } from '@supabase/supabase-js';

// Dual-mode client:
// 1) Cloud Static (GitHub Pages -> Supabase PostgREST + Auth via @supabase/supabase-js)
// 2) FastAPI API mode (when VITE_API_BASE_URL is configured or running locally via Vite proxy)

const SUPABASE_URL = (import.meta.env.VITE_SUPABASE_URL || '').replace(/\/$/, '');
const SUPABASE_ANON_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY || '';
const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

export const IS_SUPABASE_DIRECT = Boolean(SUPABASE_URL && SUPABASE_ANON_KEY);

export const supabase = IS_SUPABASE_DIRECT
  ? createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
      },
    })
  : null;

async function supaFetch(path, options = {}) {
  let token = '';
  if (supabase) {
    const { data } = await supabase.auth.getSession();
    token = data?.session?.access_token || '';
  }
  const authHeaders = {
    apikey: SUPABASE_ANON_KEY,
    'Content-Type': 'application/json',
  };
  // Authenticated user session JWT takes precedence; legacy anon JWT fallback only when unauthenticated
  if (token) {
    authHeaders.Authorization = `Bearer ${token}`;
  } else if (SUPABASE_ANON_KEY.startsWith('eyJ')) {
    authHeaders.Authorization = `Bearer ${SUPABASE_ANON_KEY}`;
  }

  const resp = await fetch(`${SUPABASE_URL}/rest/v1/${path}`, {
    headers: {
      ...authHeaders,
      ...(options.headers || {}),
    },
    ...options,
  });
  if (!resp.ok) {
    throw new Error(`Supabase ${resp.status}: ${await resp.text()}`);
  }
  const text = await resp.text();
  return text ? JSON.parse(text) : null;
}

async function apiFetch(path, options = {}) {
  const resp = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!resp.ok) {
    throw new Error(`API ${resp.status}: ${await resp.text()}`);
  }
  return resp.json();
}

function flattenSupabaseArticles(rows = []) {
  return rows.map((r) => {
    const aiRaw = r.ai_analysis;
    const ai = Array.isArray(aiRaw) ? aiRaw[0] || {} : aiRaw || {};
    return {
      ...r,
      relevance_score: ai.relevance_score ?? 0,
      importance_score: ai.importance_score ?? 0,
      ai_summary: ai.summary || '',
      key_development: ai.key_development || '',
      business_impact: ai.business_impact || '',
      confidence: ai.confidence ?? 0,
      evidence: ai.evidence || '',
      what_happened: ai.what_happened || '',
      who_involved: ai.who_involved || '',
      where_happened: ai.where_happened || '',
      why_important: ai.why_important || '',
      industry_effect: ai.industry_effect || '',
      our_business_meaning: ai.our_business_meaning || '',
      facts_vs_inference: ai.facts_vs_inference || '',
      score_breakdown: ai.score_breakdown || {},
      analysis_mode: ai.analysis_mode || '',
      provider: ai.provider || '',
      model: ai.model || '',
    };
  });
}

export const authClient = {
  async getSession() {
    if (!supabase) return null;
    const { data } = await supabase.auth.getSession();
    return data?.session || null;
  },
  onAuthStateChange(callback) {
    if (!supabase) return { unsubscribe: () => {} };
    const { data } = supabase.auth.onAuthStateChange((_event, session) => {
      callback(session);
    });
    return data.subscription;
  },
  async signIn(email, password) {
    if (!supabase) throw new Error('Supabase Auth not configured');
    const { data, error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) throw error;
    return data.session;
  },
  async signOut() {
    if (!supabase) return;
    await supabase.auth.signOut();
  },
};

export const api = {
  async getOverview() {
    if (!IS_SUPABASE_DIRECT) return apiFetch('/overview');
    const [articlesRaw, compUpdates, regUpdates, opps, notifs, reports, sources] = await Promise.all([
      supaFetch('articles?select=*,ai_analysis(*)&is_duplicate=eq.false&order=published_at.desc&limit=200'),
      supaFetch('competitor_updates?select=*,competitors(company_name,category)&order=detected_at.desc&limit=40'),
      supaFetch('regulatory_updates?select=*&order=created_at.desc&limit=40'),
      supaFetch('opportunities?select=*&order=is_bookmarked.desc,relevance_score.desc&limit=50'),
      supaFetch('notifications?select=*&order=created_at.desc&limit=30'),
      supaFetch('reports?select=*&order=report_date.desc&limit=10'),
      supaFetch('source_registry?select=*'),
    ]);
    const articles = flattenSupabaseArticles(articlesRaw || []);
    const today = new Date().toISOString().slice(0, 10);
    const importantToday = articles.filter(
      (a) => String(a.published_at || '').startsWith(today) && (a.importance_score || 0) >= 60
    );
    const catMap = {};
    articles.forEach((a) => {
      const c = a.category || 'Other';
      catMap[c] = (catMap[c] || 0) + 1;
    });
    return {
      totals: {
        articles_monitored: articles.length,
        important_today: importantToday.length || articles.filter((a) => (a.importance_score || 0) >= 60).slice(0, 10).length,
        competitor_updates: (compUpdates || []).length,
        regulatory_updates: (regUpdates || []).length,
        opportunities_detected: (opps || []).length,
        alerts_sent: (notifs || []).filter((n) => n.delivery_status === 'sent').length,
        reports_generated: (reports || []).length,
        sources_enabled: (sources || []).filter((s) => s.enabled).length,
      },
      category_distribution: Object.entries(catMap)
        .map(([category, count]) => ({ category, count }))
        .sort((a, b) => b.count - a.count),
      latest_developments: [...articles].sort((a, b) => (b.importance_score || 0) - (a.importance_score || 0)).slice(0, 8),
      latest_competitor_updates: (compUpdates || []).slice(0, 5).map((u) => ({
        ...u,
        company_name: u.competitors?.company_name || '',
      })),
      latest_regulatory_updates: (regUpdates || []).slice(0, 5),
      top_opportunities: (opps || []).slice(0, 5),
    };
  },

  async getArticles(filters = {}) {
    if (!IS_SUPABASE_DIRECT) {
      const q = new URLSearchParams();
      Object.entries(filters).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') q.set(k, String(v));
      });
      return apiFetch(`/articles?${q.toString()}`);
    }
    const rows = flattenSupabaseArticles(
      await supaFetch('articles?select=*,ai_analysis(*)&is_duplicate=eq.false&order=published_at.desc&limit=250')
    );
    const filtered = rows.filter((a) => {
      if (filters.category && filters.category !== 'all' && a.category !== filters.category) return false;
      if (filters.country && filters.country !== 'all' && a.country !== filters.country) return false;
      if (filters.source && filters.source !== 'all' && !String(a.source || '').toLowerCase().includes(filters.source.toLowerCase())) return false;
      if (filters.company && filters.company !== 'all' && !(a.company_mentions || []).includes(filters.company)) return false;
      if (filters.relevance && filters.relevance !== 'all' && a.relevance_level !== filters.relevance) return false;
      if (filters.min_importance && (a.importance_score || 0) < Number(filters.min_importance)) return false;
      if (filters.date_from && String(a.published_at || '') < filters.date_from) return false;
      if (filters.date_to && String(a.published_at || '') > `${filters.date_to}T23:59:59`) return false;
      if (filters.search) {
        const blob = `${a.title} ${a.content_summary} ${a.ai_summary}`.toLowerCase();
        if (!blob.includes(filters.search.toLowerCase())) return false;
      }
      return true;
    });
    return {
      items: filtered,
      total: filtered.length,
      facets: {
        categories: [...new Set(rows.map((r) => r.category).filter(Boolean))].sort(),
        countries: [...new Set(rows.map((r) => r.country).filter(Boolean))].sort(),
        sources: [...new Set(rows.map((r) => r.source).filter(Boolean))].sort(),
        companies: [...new Set(rows.flatMap((r) => r.company_mentions || []))].sort(),
      },
    };
  },

  async getCompetitors() {
    if (!IS_SUPABASE_DIRECT) return apiFetch('/competitors');
    const [competitors, rawUpdates] = await Promise.all([
      supaFetch('competitors?select=*&order=company_name.asc'),
      supaFetch('competitor_updates?select=*,competitors(company_name,category)&order=detected_at.desc&limit=150'),
    ]);
    return {
      competitors: competitors || [],
      updates: (rawUpdates || []).map((u) => ({
        ...u,
        company_name: u.competitors?.company_name || '',
        company_category: u.competitors?.category || '',
      })),
    };
  },

  async getOpportunities(bookmarkedOnly = false) {
    if (!IS_SUPABASE_DIRECT) return apiFetch(`/opportunities?bookmarked_only=${bookmarkedOnly}`);
    const q = bookmarkedOnly ? '&is_bookmarked=eq.true' : '';
    const items = await supaFetch(`opportunities?select=*${q}&order=is_bookmarked.desc,relevance_score.desc&limit=150`);
    return { items: items || [] };
  },

  async toggleBookmark(id, is_bookmarked, notes) {
    if (!IS_SUPABASE_DIRECT) {
      return apiFetch(`/opportunities/${id}/bookmark`, {
        method: 'PATCH',
        body: JSON.stringify({ is_bookmarked, notes }),
      });
    }
    const body = { is_bookmarked };
    if (notes !== undefined) body.notes = notes;
    const res = await supaFetch(`opportunities?id=eq.${id}`, {
      method: 'PATCH',
      headers: { Prefer: 'return=representation' },
      body: JSON.stringify(body),
    });
    return { status: 'ok', opportunity: res?.[0] };
  },

  async getSmeProblems() {
    if (!IS_SUPABASE_DIRECT) return apiFetch('/sme-problems');
    const rows = flattenSupabaseArticles(
      await supaFetch('articles?select=*,ai_analysis(*)&is_duplicate=eq.false&order=published_at.desc&limit=250')
    );
    const themes = [
      ['Bank & Multi-Bank Reconciliation', ['bank reconciliation', 'multi-bank']],
      ['UPI & Payment Gateway Matching', ['upi', 'payment gateway', 'razorpay', 'cashfree', 'stripe']],
      ['Partial & Combined Invoice Payments', ['partial payment', 'combined payment', 'invoice matching', 'invoice-to-payment']],
      ['Marketplace Settlements & Refunds', ['marketplace', 'settlement', 'refund']],
      ['Cash, Cheque & Bank Charges', ['cash reconciliation', 'cheque', 'bank charges']],
      ['Invoice Management & Manual Bookkeeping', ['invoice', 'manual bookkeeping', 'ocr', 'accounts payable']],
      ['Inventory & Stock Valuation', ['inventory', 'stock valuation']],
      ['GST / E-Invoice / Software Limitations', ['gst', '2b', 'e-invoic', 'tally', 'zoho', 'quickbooks', 'limitation', 'complaint']],
    ];
    const clusters = themes
      .map(([theme, terms]) => {
        const items = rows.filter((a) => {
          const blob = `${a.title || ''} ${a.content_summary || ''}`.toLowerCase();
          return terms.some((t) => blob.includes(t));
        });
        return { theme, frequency: items.length, items: items.slice(0, 10) };
      })
      .sort((a, b) => b.frequency - a.frequency);
    return { clusters };
  },

  async getRegulatory(authority = 'all') {
    if (!IS_SUPABASE_DIRECT) {
      return apiFetch(`/regulatory${authority && authority !== 'all' ? `?authority=${encodeURIComponent(authority)}` : ''}`);
    }
    const q = authority && authority !== 'all' ? `&authority=ilike.${encodeURIComponent(authority)}` : '';
    const items = await supaFetch(`regulatory_updates?select=*${q}&order=created_at.desc&limit=150`);
    return { items: items || [] };
  },

  async getReports(reportType = 'all', search = '') {
    if (!IS_SUPABASE_DIRECT) {
      const q = new URLSearchParams();
      if (reportType && reportType !== 'all') q.set('report_type', reportType);
      if (search) q.set('search', search);
      return apiFetch(`/reports?${q.toString()}`);
    }
    const tq = reportType && reportType !== 'all' ? `&report_type=eq.${reportType}` : '';
    const items = (await supaFetch(`reports?select=*${tq}&order=report_date.desc&limit=60`)) || [];
    const filtered = search
      ? items.filter((r) => String(r.report_content || '').toLowerCase().includes(search.toLowerCase()) || String(r.report_date || '').includes(search))
      : items;
    return { items: filtered };
  },

  async getSettings() {
    if (!IS_SUPABASE_DIRECT) return apiFetch('/settings');
    const [rawSettings, sources, logs, quotas] = await Promise.all([
      supaFetch('dashboard_settings?select=*'),
      supaFetch('source_registry?select=*&order=source_name.asc'),
      supaFetch('system_logs?select=*&order=id.desc&limit=40'),
      supaFetch('api_quota_state?select=*'),
    ]);
    const parsed = {
      alert_critical_threshold: 80,
      alert_important_threshold: 60,
      alert_moderate_threshold: 40,
      enabled_categories: [
        'Accounting Industry Intelligence',
        'AI and Accounting Automation',
        'Competitor Intelligence',
        'SME Problems and Market Gaps',
        'Indian Regulatory Intelligence',
        'Startup and Investment Intelligence',
        'Accounting Employment Intelligence',
        'Business Opportunity Radar',
      ],
      tracked_competitors: ['Tally', 'Zoho Books', 'Giddh', 'QuickBooks', 'Xero', 'FreshBooks', 'Odoo', 'Busy Accounting', 'Botkeeper', 'Pilot', 'Bench', 'Bookkeeper360', 'Zeni', 'HighRadius', 'BlackLine'],
      geographic_scope: 'Global,India',
      ai_provider: 'gemini',
      ai_model: 'gemini-2.5-flash',
      daily_report_time_ist: '20:00',
      weekly_report_day: 'sun',
      weekly_report_time_ist: '20:30',
      industry_poll_minutes: 30,
      storage_backend: 'supabase_direct_cloud',
    };
    (rawSettings || []).forEach((r) => {
      try { parsed[r.key] = JSON.parse(r.value); } catch { parsed[r.key] = r.value; }
    });
    return { settings: parsed, sources: sources || [], logs: logs || [], api_quotas: quotas || [] };
  },

  async updateSettings(patch) {
    if (!IS_SUPABASE_DIRECT) {
      return apiFetch('/settings', { method: 'PUT', body: JSON.stringify(patch) });
    }
    const now = new Date().toISOString();
    const payload = Object.entries(patch).map(([key, val]) => ({
      key,
      value: JSON.stringify(val),
      updated_at: now,
    }));
    await supaFetch('dashboard_settings?on_conflict=key', {
      method: 'POST',
      headers: { Prefer: 'resolution=merge-duplicates,return=minimal' },
      body: JSON.stringify(payload),
    });
    return this.getSettings();
  },
};
