"""Command line entry point.

    uv run jobmarket collect                 # collect from all enabled companies
    uv run jobmarket collect --only wizinc   # just one company (by its key)
    uv run jobmarket transform               # raw -> clean, only runs not processed yet
    uv run jobmarket transform --rebuild     # wipe clean and rebuild it from all raw history

The same command runs locally and in GitHub Actions; only DATABASE_URL differs.
"""

import argparse
import logging
import sys
from pathlib import Path

import httpx

from jobmarket.companies import DEFAULT_COMPANIES_FILE, load_companies
from jobmarket.config import get_settings
from jobmarket.connectors import AshbyConnector, GreenhouseConnector, LeverConnector
from jobmarket.db import get_engine, get_session_factory
from jobmarket.ingestion import Collector
from jobmarket.processing.locations import DEFAULT_LOCATIONS_FILE, load_cities
from jobmarket.processing.roles import DEFAULT_ROLES_FILE, load_roles
from jobmarket.processing.technologies import DEFAULT_TECHNOLOGIES_FILE, load_technologies
from jobmarket.transform import Transformer


def _collect(args: argparse.Namespace) -> int:
    settings = get_settings()
    companies = load_companies(args.companies)
    if args.only:
        companies = [c for c in companies if c.key in set(args.only)]
        if not companies:
            logging.error("no enabled company matches --only %s", args.only)
            return 2

    engine = get_engine()
    headers = {"User-Agent": settings.user_agent}
    with httpx.Client(timeout=settings.http_timeout_seconds, headers=headers) as client:
        collector = Collector(
            get_session_factory(engine),
            {
                "greenhouse": GreenhouseConnector(client),
                "ashby": AshbyConnector(client),
                "lever": LeverConnector(client),
            },
            environment=settings.environment,
            request_delay_seconds=settings.request_delay_seconds,
            db_size_limit_bytes=settings.db_size_limit_bytes,
            db_size_warn_ratio=settings.db_size_warn_ratio,
        )
        summary = collector.run(companies)
    engine.dispose()

    # Exit code: failed run -> 1 (GitHub Actions marks the job red and emails).
    # A partial run (some companies failed) is still exit 0; it is visible in the log and DB.
    return 1 if summary.status == "failed" else 0


def _transform(args: argparse.Namespace) -> int:
    # Display names come from companies.yaml (also disabled ones: their history stays).
    companies = load_companies(args.companies, only_enabled=False)
    engine = get_engine()
    transformer = Transformer(
        get_session_factory(engine),
        cities=load_cities(args.locations),
        roles=load_roles(args.roles),
        technologies=load_technologies(args.technologies),
        company_names={(c.ats, c.key): c.name for c in companies},
    )
    transformer.run(rebuild=args.rebuild)
    engine.dispose()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobmarket")
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("collect", help="collect jobs from all enabled companies")
    collect.add_argument("--companies", type=Path, default=DEFAULT_COMPANIES_FILE)
    collect.add_argument("--only", nargs="+", metavar="KEY", help="company keys to collect")
    collect.set_defaults(func=_collect)

    transform = sub.add_parser("transform", help="update the clean layer from the raw layer")
    transform.add_argument(
        "--rebuild", action="store_true", help="wipe the clean layer and rebuild it from all runs"
    )
    transform.add_argument("--companies", type=Path, default=DEFAULT_COMPANIES_FILE)
    transform.add_argument("--locations", type=Path, default=DEFAULT_LOCATIONS_FILE)
    transform.add_argument("--roles", type=Path, default=DEFAULT_ROLES_FILE)
    transform.add_argument("--technologies", type=Path, default=DEFAULT_TECHNOLOGIES_FILE)
    transform.set_defaults(func=_transform)

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
