"""CLI entrypoint invoked by GitHub Actions Workflows A-E."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.config import RuntimeConfig, Settings
from app.db.repository import AccountingRepository, create_store
from app.jobs.runner import CloudJobRunner


async def _execute(job: str, force: bool, max_analyze: int, send_ntfy: bool) -> dict:
    settings = Settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    store = create_store(settings)
    repo = AccountingRepository(store)
    config = RuntimeConfig(settings)
    try:
        config.load_from_db(repo.get_settings())
    except Exception:
        pass

    runner = CloudJobRunner(repo, config)
    if job in {"industry", "competitor", "regulatory", "all"}:
        return await runner.run_collection_job(job, force_poll=force, max_analyze=max_analyze)
    if job == "daily-report":
        return await runner.run_daily_report(send_ntfy=send_ntfy)
    if job == "weekly-report":
        return await runner.run_weekly_report(send_ntfy=send_ntfy)
    raise ValueError(f"Unknown job: {job}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Accounting Industry Intelligence Cloud Runner")
    parser.add_argument(
        "--job",
        choices=["industry", "competitor", "regulatory", "all", "daily-report", "weekly-report"],
        default="industry",
    )
    parser.add_argument("--force", action="store_true", help="Ignore polling intervals and poll all sources for job")
    parser.add_argument("--max-analyze", type=int, default=20)
    parser.add_argument("--no-ntfy", action="store_true")
    args = parser.parse_args()

    result = asyncio.run(_execute(args.job, args.force, args.max_analyze, send_ntfy=not args.no_ntfy))
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
