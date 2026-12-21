"""FastAPI REST endpoints for Accounting Industry Intelligence."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.collectors.sources import DEFAULT_SOURCES

router = APIRouter(prefix="/api")


class BookmarkUpdate(BaseModel):
    is_bookmarked: bool
    notes: str | None = None


class SettingsPatch(BaseModel):
    alert_critical_threshold: int | None = Field(default=None, ge=1, le=100)
    alert_important_threshold: int | None = Field(default=None, ge=1, le=100)
    alert_moderate_threshold: int | None = Field(default=None, ge=1, le=100)
    enabled_categories: list[str] | None = None
    tracked_competitors: list[str] | None = None
    geographic_scope: str | None = None
    ai_provider: str | None = None
    ai_model: str | None = None
    daily_report_time_ist: str | None = None
    weekly_report_day: str | None = None
    weekly_report_time_ist: str | None = None
    industry_poll_minutes: int | None = Field(default=None, ge=10, le=1440)


class RunJobRequest(BaseModel):
    job: str = Field(default="all", pattern="^(industry|competitor|regulatory|all)$")
    force: bool = True
    max_analyze: int = Field(default=20, ge=1, le=100)


class ReportGenerateRequest(BaseModel):
    report_type: str = Field(default="daily", pattern="^(daily|weekly)$")
    send_ntfy: bool = False


def _ctx(request: Request) -> tuple[Any, Any, Any]:
    s = request.app.state
    return s.config, s.repo, s.runner


@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    config, repo, _ = _ctx(request)
    sources = repo.get_source_registry()
    return {
        "status": "ok",
        "execution_model": "cloud_ephemeral",
        "storage_backend": config.base.resolve_backend_mode(),
        "sources_total": len(sources),
        "sources_enabled": sum(1 for s in sources if s.get("enabled")),
        "api_quotas": repo.get_api_quota_states(),
    }


@router.get("/overview")
async def get_overview(request: Request) -> dict[str, Any]:
    _, repo, _ = _ctx(request)
    return repo.get_dashboard_overview()


@router.get("/articles")
async def get_articles(
    request: Request,
    category: str | None = Query(default=None),
    country: str | None = Query(default=None),
    company: str | None = Query(default=None),
    source: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    min_importance: int | None = Query(default=None, ge=0, le=100),
    relevance: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _, repo, _ = _ctx(request)
    items = repo.query_articles(
        category=category,
        country=country,
        company=company,
        source=source,
        date_from=date_from,
        date_to=date_to,
        min_importance=min_importance,
        relevance=relevance,
        search=search,
        limit=limit,
        offset=offset,
    )
    all_items = repo.query_articles(limit=250)
    facets = {
        "categories": sorted({a.get("category") for a in all_items if a.get("category")}),
        "countries": sorted({a.get("country") for a in all_items if a.get("country")}),
        "sources": sorted({a.get("source") for a in all_items if a.get("source")}),
        "companies": sorted({c for a in all_items for c in (a.get("company_mentions") or [])}),
    }
    return {"items": items, "total": len(items), "facets": facets}


@router.get("/competitors")
async def get_competitors(request: Request) -> dict[str, Any]:
    _, repo, _ = _ctx(request)
    repo.ensure_seeded(DEFAULT_SOURCES)
    return {
        "competitors": repo.get_competitors(),
        "updates": repo.get_competitor_updates(limit=150),
    }


@router.get("/opportunities")
async def get_opportunities(
    request: Request,
    bookmarked_only: bool = Query(default=False),
) -> dict[str, Any]:
    _, repo, _ = _ctx(request)
    return {"items": repo.get_opportunities(bookmarked_only=bookmarked_only, limit=150)}


@router.patch("/opportunities/{opportunity_id}/bookmark")
async def bookmark_opportunity(opportunity_id: int, body: BookmarkUpdate, request: Request) -> dict[str, Any]:
    _, repo, _ = _ctx(request)
    updated = repo.toggle_opportunity_bookmark(opportunity_id, body.is_bookmarked, notes=body.notes)
    if not updated:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    return {"status": "ok", "opportunity": updated}


@router.get("/sme-problems")
async def get_sme_problems(request: Request) -> dict[str, Any]:
    _, repo, _ = _ctx(request)
    articles = repo.query_articles(limit=250)
    problem_themes = [
        ("Bank & Multi-Bank Reconciliation", ("bank reconciliation", "multi-bank")),
        ("UPI & Payment Gateway Matching", ("upi", "payment gateway", "razorpay", "cashfree", "stripe")),
        ("Partial & Combined Invoice Payments", ("partial payment", "combined payment", "invoice matching", "invoice-to-payment")),
        ("Marketplace Settlements & Refunds", ("marketplace", "settlement", "refund")),
        ("Cash, Cheque & Bank Charges", ("cash reconciliation", "cheque", "bank charges")),
        ("Invoice Management & Manual Bookkeeping", ("invoice", "manual bookkeeping", "ocr", "accounts payable")),
        ("Inventory & Stock Valuation", ("inventory", "stock valuation")),
        ("GST / E-Invoice / Software Limitations", ("gst", "2b", "e-invoic", "tally", "zoho", "quickbooks", "limitation", "complaint")),
    ]
    clusters = []
    for label, terms in problem_themes:
        matched = []
        for a in articles:
            blob = f"{a.get('title', '')} {a.get('content_summary', '')}".lower()
            if any(t in blob for t in terms):
                matched.append(a)
        if matched or True:
            clusters.append(
                {
                    "theme": label,
                    "frequency": len(matched),
                    "items": matched[:10],
                }
            )
    clusters.sort(key=lambda c: c["frequency"], reverse=True)
    return {"clusters": clusters}


@router.get("/regulatory")
async def get_regulatory(request: Request, authority: str | None = Query(default=None)) -> dict[str, Any]:
    _, repo, _ = _ctx(request)
    return {"items": repo.get_regulatory_updates(authority=authority, limit=150)}


@router.get("/reports")
async def get_reports(request: Request, report_type: str | None = Query(default=None), search: str | None = Query(default=None)) -> dict[str, Any]:
    _, repo, _ = _ctx(request)
    items = repo.get_reports(report_type=report_type, limit=60)
    if search:
        q = search.lower()
        items = [r for r in items if q in str(r.get("report_content", "")).lower() or q in str(r.get("report_date", "")).lower()]
    return {"items": items}


@router.post("/reports/generate")
async def generate_report(body: ReportGenerateRequest, request: Request) -> dict[str, Any]:
    _, _, runner = _ctx(request)
    if body.report_type == "weekly":
        rep = await runner.run_weekly_report(send_ntfy=body.send_ntfy)
    else:
        rep = await runner.run_daily_report(send_ntfy=body.send_ntfy)
    return {"status": "ok", "report": rep}


@router.get("/notifications")
async def get_notifications(request: Request) -> dict[str, Any]:
    _, repo, _ = _ctx(request)
    return {"items": repo.get_notifications(limit=100)}


@router.get("/settings")
async def get_settings(request: Request) -> dict[str, Any]:
    config, repo, _ = _ctx(request)
    return {
        "settings": config.to_public_dict(),
        "sources": repo.get_source_registry(),
        "logs": repo.get_system_logs(limit=40),
        "api_quotas": repo.get_api_quota_states(),
    }


@router.put("/settings")
async def update_settings(body: SettingsPatch, request: Request) -> dict[str, Any]:
    config, repo, _ = _ctx(request)
    persisted = config.update(body.model_dump(exclude_none=True))
    repo.save_settings(persisted)
    repo.log_event("settings", "ok", f"Updated dashboard settings: {sorted(persisted.keys())}")
    return {"status": "ok", "settings": config.to_public_dict()}


@router.post("/jobs/run")
async def run_job_now(body: RunJobRequest, request: Request) -> dict[str, Any]:
    _, _, runner = _ctx(request)
    res = await runner.run_collection_job(body.job, force_poll=body.force, max_analyze=body.max_analyze)
    return {"status": "ok", "result": res}
