# System Architecture — Accounting Industry Intelligence

## Architecture Overview

```
Global Sources (Accounting Today, JofA, Finextra, ET MSME, Reddit r/Bookkeeping & r/IndiaTax,
                Xero/QuickBooks/Odoo/FreshBooks blogs, RBI/GST/CBIC/MCA/ICAI, GDELT 2.0)
        │
        ▼  [GitHub Actions Workflows A, B, C — Ephemeral Cloud Runners]
Collection + Incremental Polling (source_registry polling_interval)
        │
        ▼
Cleaning, Company Extraction (15 tracked competitors) & 4-Layer Deduplication
        │
        ▼
Accounting Relevance Filter (4 levels × 8 categories, anchored to reconciliation/AI/SMEs)
        │
        ├──► Gemini Free-Tier LLM (with HTTP 429 cooldown + Rule-Based Fallback + Queueing)
        │         ├─► 6-Question Intelligence Summary & 100-Pt Importance Score
        │         ├─► Competitor Updates (competitor_updates)
        │         ├─► Business Opportunity Radar (opportunities)
        │         └─► Indian Regulatory Classifier (regulatory_updates)
        │
        ├──► Supabase PostgreSQL (10 core tables + RLS policies)
        │         ▲
        │         └── React + Vite + Recharts Dashboard on GitHub Pages (anon read-only RLS)
        │
        └──► ntfy Push Engine (Critical >=80, Important >=60, Daily & Weekly Reports)
```

## Security & Row Level Security (RLS)
- **GitHub Secrets** hold `SUPABASE_SERVICE_ROLE_KEY`, `GEMINI_API_KEY`, `NTFY_TOPIC`, and `NTFY_TOKEN`.
- **GitHub Pages Frontend** only receives `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` (public read key scoped by Supabase RLS).
- **`ntfy` topics and LLM keys are never stored in Supabase tables or frontend bundles.**
