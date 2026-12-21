# Free-Tier Cost Breakdown, Quotas & Cloud Limitations

This platform is engineered to run at **₹0/month** with **zero local always-on laptop dependency** and **zero silent paid upgrades**.

---

## Monthly Cost Breakdown

| Component | Free Tier Allowance | Monthly Cost | Safeguards |
|---|---|---:|---|
| **GitHub Actions** (Public Repo) | **Unlimited** standard Ubuntu runner minutes | **₹0** | Incremental polling intervals (`30m` / `180m` / `360m`) prevent redundant fetches |
| **GitHub Actions** (Private Repo) | **2,000 minutes/month** | **₹0** | See cron tuning guidance below to stay under 2,000 min/month |
| **GitHub Pages** | 100 GB bandwidth/month, static hosting (**Public repo required on GitHub Free personal accounts**) | **₹0** | Serves compiled Vite SPA statically |
| **Supabase Free Tier** | 500 MB PostgreSQL, 5 GB egress, unlimited API requests | **₹0** | Deduplication keeps row growth lean; 2 projects free |
| **Google Gemini API** (Free Tier) | Free RPM/RPD quota (`gemini-2.5-flash`) | **₹0** | **Never switches to a paid model/API**; enters 30m cooldown on HTTP 429 & uses deterministic rule fallback |
| **ntfy.sh** | Free Android push notifications | **₹0** | Only Critical (`>=80`) and Important (`>=60`) + Daily/Weekly reports trigger pushes |
| **Total** | | **₹0 / month** | |

---

## Important Free-Tier Limitations to Know

1. **Private GitHub Repo Actions Budget (2,000 min/month)**:
   - Each Python workflow run takes ~35–55 seconds (`pip` cache enabled).
   - Running Workflow A every 30 min = `48 runs/day × 30 days = 1,440 runs` (~1,200 min/month), plus Workflows B, C, D, E (~200 min/month) ≈ **1,400–1,650 min/month** (within 2,000 min, though tight).
   - If you keep the repo **private**, consider changing Workflow A cron from `*/30 * * * *` to `0 * * * *` (hourly) to keep usage around ~800 min/month with generous headroom. In a **public repo**, standard runners are unlimited (still keep secrets exclusively in GitHub Secrets!).

2. **GitHub Actions Cron Queue Delays**:
   - Scheduled GitHub workflows are best-effort; during peak UTC `:00` and `:30` minutes, execution may be delayed **5–25 minutes**.

3. **Supabase Free Tier Project Pausing**:
   - Free Supabase projects pause after **7 days of complete API inactivity**. Because Workflow A runs every 30 minutes and reads/writes to Supabase, the project remains continuously active automatically.

4. **Gemini API Free-Tier Rate & Daily Limits**:
   - When `GEMINI_API_KEY` hits HTTP `429` or is omitted, `ConfigurableLLMClient` logs cooldown in `api_quota_state`, saves all articles to Supabase using the deterministic Rule-Based Engine, marks `is_queued_for_llm = true`, and automatically upgrades queued articles once free quota resets. **Paid fallbacks are strictly disabled unless you explicitly change `AI_PROVIDER` and provide keys.**

5. **Regulatory & Competitor Integrity**:
   - Indian regulatory items from `.gov.in` / `rbi.org.in` / `icai.org` are tagged `Official Notification`; news summaries are tagged `News Report / Commentary`. Always verify the linked official PDF/circular before relying on any compliance interpretation.
   - Competitor capabilities and pricing are never invented; only updates detected from verified URLs are recorded.
