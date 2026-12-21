"""Configuration, monitoring taxonomy, tracked competitors, and runtime settings."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INDUSTRY_CATEGORIES: list[str] = [
    "Accounting Industry Intelligence",
    "AI and Accounting Automation",
    "Competitor Intelligence",
    "SME Problems and Market Gaps",
    "Indian Regulatory Intelligence",
    "Startup and Investment Intelligence",
    "Accounting Employment Intelligence",
    "Business Opportunity Radar",
]

TRACKED_COMPETITORS: list[dict[str, str]] = [
    {
        "company_name": "Tally",
        "website": "https://tallysolutions.com/",
        "category": "Accounting Software",
        "description": "Dominant Indian SME accounting, GST compliance, and inventory management software (TallyPrime).",
    },
    {
        "company_name": "Zoho Books",
        "website": "https://www.zoho.com/in/books/",
        "category": "Accounting Software",
        "description": "Cloud GST-compliant accounting suite popular with Indian and global SMEs.",
    },
    {
        "company_name": "Giddh",
        "website": "https://giddh.com/",
        "category": "Accounting Software",
        "description": "Indian cloud accounting platform focused on automation, multi-currency, and GST filing.",
    },
    {
        "company_name": "QuickBooks",
        "website": "https://quickbooks.intuit.com/",
        "category": "Accounting Software",
        "description": "Intuit global cloud accounting and bookkeeping ecosystem with AI assistant integrations.",
    },
    {
        "company_name": "Xero",
        "website": "https://www.xero.com/",
        "category": "Accounting Software",
        "description": "Global cloud accounting platform widely adopted by SMEs and advisory bookkeeping practices.",
    },
    {
        "company_name": "FreshBooks",
        "website": "https://www.freshbooks.com/",
        "category": "Accounting Software",
        "description": "Cloud invoicing and small-business accounting platform for service businesses.",
    },
    {
        "company_name": "Odoo",
        "website": "https://www.odoo.com/app/accounting",
        "category": "Accounting Software",
        "description": "Open-core modular ERP and AI-assisted accounting, OCR, and bank reconciliation suite.",
    },
    {
        "company_name": "Busy Accounting",
        "website": "https://busy.in/",
        "category": "Accounting Software",
        "description": "Indian GST billing, accounting, and inventory software serving MSMEs and traders.",
    },
    {
        "company_name": "Botkeeper",
        "website": "https://www.botkeeper.com/",
        "category": "Accounting Service Provider",
        "description": "AI-powered automated bookkeeping and human-assisted accounting platform for firms.",
    },
    {
        "company_name": "Pilot",
        "website": "https://pilot.com/",
        "category": "Accounting Service Provider",
        "description": "Tech-enabled bookkeeping, CFO, and tax preparation service provider for startups and SMEs.",
    },
    {
        "company_name": "Bench",
        "website": "https://bench.co/",
        "category": "Accounting Service Provider",
        "description": "Online small-business bookkeeping service combining software workflows and dedicated bookkeepers.",
    },
    {
        "company_name": "Bookkeeper360",
        "website": "https://www.bookkeeper360.com/",
        "category": "Accounting Service Provider",
        "description": "Tech-enabled bookkeeping, advisory, and payroll service integrated with QuickBooks and Xero.",
    },
    {
        "company_name": "Zeni",
        "website": "https://www.zeni.ai/",
        "category": "Accounting Service Provider",
        "description": "AI-powered bookkeeping, financial operations, and real-time reporting platform.",
    },
    {
        "company_name": "HighRadius",
        "website": "https://www.highradius.com/",
        "category": "Financial Automation",
        "description": "Autonomous finance platform specializing in order-to-cash, cash application, and reconciliation.",
    },
    {
        "company_name": "BlackLine",
        "website": "https://www.blackline.com/",
        "category": "Financial Automation",
        "description": "Enterprise financial close, transaction matching, and account reconciliation automation platform.",
    },
]


class Settings(BaseSettings):
    """Environment-backed settings (all secrets supplied via GitHub Secrets / .env)."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Supabase
    supabase_url: str = Field(default="", alias="SUPABASE_URL")
    supabase_service_role_key: str = Field(default="", alias="SUPABASE_SERVICE_ROLE_KEY")
    supabase_db_url: str = Field(default="", alias="SUPABASE_DB_URL")
    storage_backend: str = Field(default="auto", alias="STORAGE_BACKEND")
    local_sqlite_path: str = Field(default="data/accounting_intel_local.db", alias="LOCAL_SQLITE_PATH")

    # AI Intelligence
    ai_provider: str = Field(default="gemini", alias="AI_PROVIDER")
    ai_model: str = Field(default="gemini-2.5-flash", alias="AI_MODEL")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    openrouter_api_key: str = Field(default="", alias="OPENROUTER_API_KEY")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(default="", alias="OPENAI_BASE_URL")

    # ntfy Android push notifications
    ntfy_server_url: str = Field(default="https://ntfy.sh", alias="NTFY_SERVER_URL")
    ntfy_topic: str = Field(default="", alias="NTFY_TOPIC")
    ntfy_token: str = Field(default="", alias="NTFY_TOKEN")

    # Alert thresholds (0-100)
    alert_critical_threshold: int = Field(default=80, alias="ALERT_CRITICAL_THRESHOLD")
    alert_important_threshold: int = Field(default=60, alias="ALERT_IMPORTANT_THRESHOLD")
    alert_moderate_threshold: int = Field(default=40, alias="ALERT_MODERATE_THRESHOLD")

    # Cloud scheduling & scope
    industry_poll_minutes: int = Field(default=30, alias="INDUSTRY_POLL_MINUTES")
    daily_report_time_ist: str = Field(default="20:00", alias="DAILY_REPORT_TIME_IST")
    weekly_report_day: str = Field(default="sun", alias="WEEKLY_REPORT_DAY")
    weekly_report_time_ist: str = Field(default="20:30", alias="WEEKLY_REPORT_TIME_IST")
    geographic_scope: str = Field(default="Global,India", alias="GEOGRAPHIC_SCOPE")

    frontend_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="FRONTEND_ORIGINS",
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    def resolved_sqlite_path(self) -> Path:
        p = Path(self.local_sqlite_path)
        return p if p.is_absolute() else PROJECT_ROOT / p

    def resolve_backend_mode(self) -> str:
        mode = (self.storage_backend or "auto").lower().strip()
        if mode != "auto":
            return mode
        if self.supabase_url.strip() and self.supabase_service_role_key.strip():
            return "supabase_rest"
        if self.supabase_db_url.strip():
            return "postgres"
        return "sqlite"

    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.frontend_origins.split(",") if o.strip()]


class RuntimeConfig:
    """Combines environment config with non-secret dashboard settings stored in DB."""

    EDITABLE_KEYS = {
        "alert_critical_threshold",
        "alert_important_threshold",
        "alert_moderate_threshold",
        "enabled_categories",
        "tracked_competitors",
        "geographic_scope",
        "ai_provider",
        "ai_model",
        "daily_report_time_ist",
        "weekly_report_day",
        "weekly_report_time_ist",
        "industry_poll_minutes",
    }

    def __init__(self, base: Settings | None = None) -> None:
        self.base = base or Settings()
        self._overrides: dict[str, Any] = {
            "enabled_categories": list(INDUSTRY_CATEGORIES),
            "tracked_competitors": [c["company_name"] for c in TRACKED_COMPETITORS],
        }

    def load_from_db(self, db_settings: dict[str, str]) -> None:
        for key, raw_val in db_settings.items():
            if key in self.EDITABLE_KEYS:
                try:
                    self._overrides[key] = json.loads(raw_val)
                except json.JSONDecodeError:
                    self._overrides[key] = raw_val

    def get(self, key: str) -> Any:
        if key in self._overrides and self._overrides[key] not in (None, ""):
            return self._overrides[key]
        if hasattr(self.base, key):
            return getattr(self.base, key)
        return self._overrides.get(key)

    def update(self, patch: dict[str, Any]) -> dict[str, str]:
        to_persist: dict[str, str] = {}
        for key, val in patch.items():
            if key not in self.EDITABLE_KEYS or val is None:
                continue
            if key in {
                "alert_critical_threshold",
                "alert_important_threshold",
                "alert_moderate_threshold",
                "industry_poll_minutes",
            }:
                val = int(val)
            elif key == "enabled_categories":
                val = [c for c in val if c in INDUSTRY_CATEGORIES] or list(INDUSTRY_CATEGORIES)
            self._overrides[key] = val
            to_persist[key] = json.dumps(val)
        return to_persist

    def to_public_dict(self) -> dict[str, Any]:
        """Return strictly non-secret settings safe for dashboard & API exposure."""
        return {
            "alert_critical_threshold": int(self.get("alert_critical_threshold")),
            "alert_important_threshold": int(self.get("alert_important_threshold")),
            "alert_moderate_threshold": int(self.get("alert_moderate_threshold")),
            "enabled_categories": list(self.get("enabled_categories") or INDUSTRY_CATEGORIES),
            "available_categories": list(INDUSTRY_CATEGORIES),
            "tracked_competitors": list(self.get("tracked_competitors") or []),
            "geographic_scope": str(self.get("geographic_scope") or "Global,India"),
            "ai_provider": str(self.get("ai_provider") or "gemini"),
            "ai_model": str(self.get("ai_model") or "gemini-2.5-flash"),
            "daily_report_time_ist": str(self.get("daily_report_time_ist") or "20:00"),
            "weekly_report_day": str(self.get("weekly_report_day") or "sun"),
            "weekly_report_time_ist": str(self.get("weekly_report_time_ist") or "20:30"),
            "industry_poll_minutes": int(self.get("industry_poll_minutes") or 30),
            "storage_backend": self.base.resolve_backend_mode(),
            "ntfy_configured": bool(self.base.ntfy_topic.strip()),
            "gemini_configured": bool(self.base.gemini_api_key.strip()),
        }
