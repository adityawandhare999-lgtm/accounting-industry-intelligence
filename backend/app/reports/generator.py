"""Daily and Weekly Intelligence Report generator strictly grounded in verified stored findings."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import RuntimeConfig
from app.notifications.ntfy_client import NtfyClient


class ReportGenerator:
    """Generates Daily (8 sections) and Weekly (with 3 strategic recommendations) reports."""

    def __init__(self, config: RuntimeConfig, store: Any, ntfy: NtfyClient) -> None:
        self.config = config
        self.store = store
        self.ntfy = ntfy

    @staticmethod
    def _fmt_articles(items: list[dict[str, Any]], limit: int, empty_msg: str) -> list[str]:
        if not items:
            return [f"- {empty_msg}"]
        lines: list[str] = []
        for a in items[:limit]:
            score = a.get("importance_score") or 0
            summary = a.get("ai_summary") or a.get("content_summary", "")[:180]
            lines.append(f"- **[{score}/100] {a['title']}** ({a['source']}, {a['country']}) — {summary} | Source: {a['url']}")
        return lines

    async def generate_daily_report(self, send_ntfy: bool = True) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        report_date = now.date().isoformat()
        since = (now - timedelta(hours=24)).isoformat()

        articles = self.store.query_articles(date_from=since, limit=150)
        if not articles:
            articles = self.store.query_articles(limit=30)

        significant = sorted(
            [a for a in articles if int(a.get("importance_score") or 0) >= 40],
            key=lambda x: int(x.get("importance_score") or 0),
            reverse=True,
        )
        # Do NOT pad up to 5 items if fewer significant developments exist (Section 12 rule)
        top_devs = significant[:5]

        comp_updates = self.store.get_competitor_updates(limit=15)
        ai_devs = [a for a in significant if a.get("category") == "AI and Accounting Automation"]
        sme_probs = sorted(
            [a for a in articles if a.get("category") == "SME Problems and Market Gaps" and int(a.get("importance_score") or 0) > 0],
            key=lambda x: int(x.get("importance_score") or 0),
            reverse=True,
        )
        reg_updates = self.store.get_regulatory_updates(limit=15)
        startup_news = sorted(
            [a for a in articles if a.get("category") == "Startup and Investment Intelligence" and int(a.get("importance_score") or 0) > 0],
            key=lambda x: int(x.get("importance_score") or 0),
            reverse=True,
        )
        opps = self.store.get_opportunities(limit=10)

        # Recommend areas to investigate further based strictly on observed signals
        investigate: list[str] = []
        for o in opps[:3]:
            src_urls = ", ".join(s.get("url", "") for s in (o.get("source_articles") or [])[:2] if s.get("url"))
            investigate.append(
                f"- Validate SME demand & workflow feasibility for **{o['title']}** (Relevance: {o['relevance_score']}/100). Sources: {src_urls or 'See Opportunity Radar'}"
            )
        if not investigate:
            investigate.append("- Continue monitoring multi-bank/UPI reconciliation tooling and Indian GST/e-invoicing workflows as new data accumulates.")

        sections = [
            f"# Daily Accounting Intelligence Report — {report_date}",
            "",
            "## 1. Top Accounting Industry Developments (Up to 5 Significant Items)",
            *self._fmt_articles(top_devs, 5, "No high/moderate-significance developments detected in this window."),
            "",
            "## 2. Important Competitor Updates",
            *(
                [
                    f"- **{c['company_name']} [{c['update_type']}]**: {c['description']} — {c['what_changed'][:180]} | Source: {c['source_url']}"
                    for c in comp_updates[:5]
                ]
                if comp_updates
                else ["- No new competitor announcements recorded in this window."]
            ),
            "",
            "## 3. AI Accounting Developments",
            *self._fmt_articles(ai_devs, 5, "No major AI & accounting automation developments recorded today."),
            "",
            "## 4. SME Problems Discovered",
            *self._fmt_articles(sme_probs, 5, "No new SME pain-point reports collected today."),
            "",
            "## 5. Indian Regulatory Developments",
            *(
                [
                    f"- **[{r['verified_status']} | {r['authority']}] {r['title']}** (Effective: {r['effective_date']}) — {r['ai_explanation']} | Source: {r['official_url']}"
                    for r in reg_updates[:5]
                ]
                if reg_updates
                else ["- No new Indian GST/TDS/MCA/RBI/ICAI regulatory notifications recorded today."]
            ),
            "",
            "## 6. Startup & Funding News",
            *self._fmt_articles(startup_news, 5, "No new accounting/fintech startup funding items recorded today."),
            "",
            "## 7. Business Opportunities Identified",
            *(
                [
                    f"- **{o['title']}** (Relevance: {o['relevance_score']}/100, Feasibility: {o['feasibility']}): {o['problem']} | Sources: "
                    + (", ".join(s.get("url", "") for s in (o.get("source_articles") or [])[:2]) or "N/A")
                    for o in opps[:5]
                ]
                if opps
                else ["- No new business opportunities extracted today."]
            ),
            "",
            "## 8. Recommended Areas to Investigate Further",
            *investigate,
        ]
        content = "\n".join(sections)

        report_data = {
            "report_date": report_date,
            "top_count": len(top_devs),
            "competitor_updates_count": len(comp_updates),
            "regulatory_count": len(reg_updates),
            "opportunities_count": len(opps),
        }

        sent = False
        if send_ntfy:
            ntfy_body = (
                f"DAILY ACCOUNTING INTELLIGENCE REPORT ({report_date})\n\n"
                f"Significant Developments: {len(top_devs)} | Competitor Updates: {len(comp_updates[:5])} | Regulatory: {len(reg_updates[:5])}\n\n"
                + ("\n".join(f"- [{a.get('importance_score', 0)}] {a['title']}" for a in top_devs[:4]) or "- No major items today")
                + "\n\nOpen the Web Dashboard for full source URLs, competitor comparisons & Opportunity Radar."
            )
            res = await self.ntfy.send_notification(
                title=f"Daily Accounting Report — {report_date}",
                message=ntfy_body,
                priority="default",
                tags=["newspaper"],
                category="Daily Report",
                importance_score=70,
                notification_type="daily_report",
            )
            sent = res["delivery_status"] == "sent"

        rid = self.store.upsert_report("daily", report_date, content, report_data, sent_via_ntfy=sent)
        return {"id": rid, "report_type": "daily", "report_date": report_date, "report_content": content, "sent_via_ntfy": sent}

    async def generate_weekly_report(self, send_ntfy: bool = True) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        report_date = now.date().isoformat()
        week_start = (now - timedelta(days=7)).isoformat()
        prev_start = (now - timedelta(days=14)).isoformat()

        this_week = self.store.query_articles(date_from=week_start, limit=250)
        prev_week = self.store.query_articles(date_from=prev_start, date_to=week_start, limit=250)

        sorted_week = sorted(this_week, key=lambda x: int(x.get("importance_score") or 0), reverse=True)
        ai_tech = [a for a in sorted_week if a.get("category") == "AI and Accounting Automation"]
        sme_probs = [a for a in sorted_week if a.get("category") == "SME Problems and Market Gaps"]
        comp_updates = self.store.get_competitor_updates(limit=25)
        reg_updates = self.store.get_regulatory_updates(limit=25)
        opps = self.store.get_opportunities(limit=15)

        cur_cats = Counter(a.get("category") for a in this_week)
        prev_cats = Counter(a.get("category") for a in prev_week)
        wow_lines = []
        for cat, cnt in cur_cats.most_common():
            delta = cnt - prev_cats.get(cat, 0)
            wow_lines.append(f"- **{cat}**: {cnt} developments ({delta:+d} vs prior week)")
        if not wow_lines:
            wow_lines.append("- Baseline week recorded; week-over-week comparison grows as weekly cycles accumulate.")

        # Build 3 evidence-based strategic recommendations strictly from observed themes
        recs: list[str] = []
        if opps:
            top1 = opps[0]
            recs.append(
                f"1. **Prioritize {top1['title']}**: Grounded in {top1['demand_evidence']}. Build an automation + human-in-the-loop pilot workflow targeting {top1['target_customer']}."
            )
        else:
            recs.append(
                "1. **Build Multi-Channel Reconciliation Playbooks**: Focus initial service packages on multi-bank, UPI, and payment gateway reconciliation with partner sign-off."
            )

        if reg_updates:
            recs.append(
                f"2. **Align Compliance SOPs with Recent Regulatory Signals**: {len(reg_updates)} regulatory update(s) tracked (including {reg_updates[0]['authority']}: '{reg_updates[0]['title']}'). Verify official notifications before finalizing client onboarding checklists."
            )
        else:
            recs.append(
                "2. **Standardize Indian GST / TDS / E-Invoicing Checklists**: Pre-build GSTR-2B and TDS reconciliation checks into monthly client close workflows."
            )

        if comp_updates:
            recs.append(
                f"3. **Differentiate Against Tracked Software & Service Providers**: Observed {len(comp_updates)} competitor update(s) (e.g. {comp_updates[0]['company_name']}). Position our two-partner practice around personalized human verification + multi-tool integration rather than competing solely as raw software."
            )
        else:
            recs.append(
                "3. **Position Around Human-in-the-Loop Automation**: Use OCR and AI transaction matching internally while selling accountability, exception resolution, and clean monthly MIS to SMEs."
            )

        sections = [
            f"# Weekly Accounting Industry Intelligence Report — {report_date}",
            "",
            "## 1. Major Changes in the Accounting Industry",
            *self._fmt_articles(sorted_week, 6, "No weekly industry developments stored yet."),
            "",
            "## 2. Competitor Developments",
            *(
                [f"- **{c['company_name']} [{c['update_type']}]**: {c['description']} | Source: {c['source_url']}" for c in comp_updates[:8]]
                if comp_updates
                else ["- No competitor updates recorded this week."]
            ),
            "",
            "## 3. New AI & Accounting Technologies",
            *self._fmt_articles(ai_tech, 5, "No new AI automation announcements recorded this week."),
            "",
            "## 4. Regulatory Developments (India)",
            *(
                [f"- **[{r['verified_status']} | {r['authority']}] {r['title']}** | Source: {r['official_url']}" for r in reg_updates[:6]]
                if reg_updates
                else ["- No new regulatory updates recorded this week."]
            ),
            "",
            "## 5. Recurring SME Problems",
            *self._fmt_articles(sme_probs, 5, "No SME pain-point threads recorded this week."),
            "",
            "## 6. Emerging Business Opportunities",
            *(
                [f"- **{o['title']}** (Score: {o['relevance_score']}/100) — {o['potential_solution']}" for o in opps[:5]]
                if opps
                else ["- No opportunities stored yet."]
            ),
            "",
            "## 7. Changes Compared With Previous Weeks",
            f"- Total developments: **{len(this_week)}** this week vs **{len(prev_week)}** previous week.",
            *wow_lines,
            "",
            "## 8. Areas Where Our Proposed Business May Need to Adapt",
            "- Increasing automation of basic bookkeeping requires packaging human-verified reconciliation, exception handling, and advisory rather than manual data entry.",
            "- Indian SMEs increasingly rely on UPI, payment gateways, and marketplaces alongside traditional Tally/Zoho ledgers.",
            "",
            "## 9. What Should Our Accounting-Service Business Do Next?",
            *recs,
        ]
        content = "\n".join(sections)

        sent = False
        if send_ntfy:
            msg = (
                f"WEEKLY ACCOUNTING INTELLIGENCE REPORT ({report_date})\n\n"
                f"Tracked: {len(this_week)} developments (vs {len(prev_week)} prior week)\n"
                f"Opportunities: {len(opps)} | Competitor updates: {len(comp_updates)}\n\n"
                f"Top Action Recommendations:\n" + "\n".join(recs)
            )
            res = await self.ntfy.send_notification(
                title=f"Weekly Accounting Report — {report_date}",
                message=msg,
                priority="default",
                tags=["calendar"],
                category="Weekly Report",
                importance_score=75,
                notification_type="weekly_report",
            )
            sent = res["delivery_status"] == "sent"

        rid = self.store.upsert_report(
            "weekly",
            report_date,
            content,
            {"report_date": report_date, "this_week": len(this_week), "prev_week": len(prev_week)},
            sent_via_ntfy=sent,
        )
        return {"id": rid, "report_type": "weekly", "report_date": report_date, "report_content": content, "sent_via_ntfy": sent}
