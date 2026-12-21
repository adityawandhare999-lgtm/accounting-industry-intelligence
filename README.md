# Accounting Industry Intelligence — Cloud Research & Opportunity Platform

A **100% cloud-hosted, ₹0/month** AI research department that monitors the global accounting industry, tracks 15 key competitors, analyzes SME bookkeeping & reconciliation problems, monitors official Indian regulatory announcements (GST, CBIC, Income Tax, MCA, RBI, ICAI), discovers business opportunities, and delivers prioritized alerts to your Android phone via **ntfy** — **with zero requirement for your laptop to stay switched on**.

---

## Cloud Stack (₹0 / Month Free Tier)

| Layer | Service | Role |
|---|---|---|
| Cloud Execution | **GitHub Actions** | Runs Workflows A–E on schedule (no local daemon) |
| AI Intelligence | **Google Gemini API** (`gemini-2.5-flash`) | 6-question summaries, competitor comparisons, opportunity detection |
| Cloud Database | **Supabase PostgreSQL** | Persistent storage across 10 core tables + RLS |
| Android Push | **ntfy** (`ntfy.sh`) | Priority push alerts with source links |
| Web Dashboard | **React + Vite + Recharts on GitHub Pages** | 24/7 responsive dashboard (desktop & Android) |
| Optional API | **FastAPI** | Stateless REST API if self-hosting or testing locally |

---

## Complete Cloud Setup Guide (15 Minutes, No Laptop Required Afterwards)

### Step 1: Create Your Free Supabase Database
1. Create a free project at [supabase.com](https://supabase.com/).
2. Open **SQL Editor** in your Supabase dashboard and run [`supabase/migrations/001_initial_schema.sql`](supabase/migrations/001_initial_schema.sql).
   - This creates all required tables (`articles`, `ai_analysis`, `competitors`, `competitor_updates`, `opportunities`, `regulatory_updates`, `notifications`, `reports`, `source_registry`, `system_logs`, plus `api_quota_state`, `dashboard_settings`), indexes, unique constraints, and Row Level Security policies.
3. From **Project Settings → API**, note:
   - `Project URL` (`SUPABASE_URL`)
   - `anon public` key (`VITE_SUPABASE_ANON_KEY`)
   - `service_role secret` key (`SUPABASE_SERVICE_ROLE_KEY` — **never expose in frontend**)

### Step 2: Create a Private-Style ntfy Topic on Android
1. Install **ntfy** on Android ([Google Play](https://play.google.com/store/apps/details?id=io.heckel.ntfy)).
2. Choose a random, hard-to-guess topic (e.g. `acct-intel-7b9d4c1f-k9p2`) and subscribe to it in the app.
   > **Security warning:** Public `ntfy.sh` topics are not encrypted or authenticated by default. Anyone guessing the exact topic name could read or post to it. Keep it strictly inside GitHub Secrets and never commit it to code or frontend variables.

### Step 3: Get a Free Google Gemini API Key
1. Generate a free API key in [Google AI Studio](https://aistudio.google.com/).
2. Keep billing **disabled** so you never incur accidental charges. When free quota is exhausted, the platform automatically falls back to its built-in deterministic rule engine and queues items for later LLM upgrade.

### Step 4: Configure GitHub Repository Secrets & Variables
Push this repository to GitHub, then open **Settings → Secrets and variables → Actions**:

**Secrets** (strictly server-side for GitHub Actions):
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `GEMINI_API_KEY`
- `NTFY_TOPIC`
- `NTFY_SERVER_URL` (optional, defaults to `https://ntfy.sh`)
- `NTFY_TOKEN` (optional, if using authenticated/self-hosted ntfy)

**Variables** (for GitHub Actions & GitHub Pages static frontend):
- `VITE_SUPABASE_URL` = your Supabase Project URL
- `VITE_SUPABASE_ANON_KEY` = your Supabase `anon` public key
- `AI_PROVIDER` = `gemini` (or `rule_based`)
- `AI_MODEL` = `gemini-2.5-flash`

### Step 5: Enable GitHub Pages
1. In GitHub **Settings → Pages**, set **Source** to **GitHub Actions**.
2. Run or trigger the **Deploy Dashboard to GitHub Pages** workflow (`.github/workflows/deploy-dashboard.yml`).
3. Your dashboard is now live 24/7 at `https://<your-username>.github.io/<repo-name>/`!

### Step 6: Trigger & Verify Workflows A–E
In GitHub **Actions**, manually click **Run workflow** on:
1. `Workflow A: Industry Monitoring` (runs automatically every ~30 minutes)
2. `Workflow B: Competitor Monitoring` (runs automatically at 08:00 & 20:00 IST)
3. `Workflow C: Indian Regulatory Monitoring` (runs automatically 4x daily IST)
4. `Workflow D: Daily Intelligence Report` (runs daily at 20:00 IST)
5. `Workflow E: Weekly Intelligence Report` (runs Sunday at 20:30 IST)

---

## Local Verification & Testing (Optional Developer Mode)

You never need your laptop running for production. To run tests or inspect locally:
```bash
cd backend
pip install -r requirements.txt
cd ..
pytest -v
```

To execute a one-shot end-to-end demonstration locally into an isolated test SQLite database (no cloud secrets required):
```bash
cd backend
python run_job.py --job all --force --no-ntfy
python run_job.py --job daily-report --no-ntfy
python run_job.py --job weekly-report --no-ntfy
```

See [`docs/DEPLOYMENT_AND_COSTS.md`](docs/DEPLOYMENT_AND_COSTS.md) for the complete ₹0 cost breakdown and free-tier limits.
