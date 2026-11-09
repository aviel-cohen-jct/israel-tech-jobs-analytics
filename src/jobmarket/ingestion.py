"""Collection into the raw layer.

For every company:
  1. fetch all open jobs from its ATS (via a connector),
  2. record the fetch in raw.source_fetches, including the IDs of all jobs seen,
  3. store a job's full JSON in raw.job_payloads only if it is new or its content changed (D-12).

One company failing never stops the run, and each company is written in its own transaction,
so a failure can't leave half-written data. At the end the DB size is recorded (D-13).
"""

import hashlib
import json
import logging
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from jobmarket.companies import Company
from jobmarket.connectors.base import Connector, FetchError
from jobmarket.db.models import IngestionRun, JobPayload, SourceFetch

log = logging.getLogger(__name__)


def content_hash(job: dict[str, Any]) -> str:
    """Stable SHA-256 of a job's JSON. Key order does not matter."""
    canonical = json.dumps(job, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class CompanyOutcome:
    source: str
    company_key: str
    success: bool
    jobs_count: int = 0
    new_payloads: int = 0
    error: str | None = None


@dataclass
class RunSummary:
    run_id: int
    status: str
    outcomes: list[CompanyOutcome] = field(default_factory=list)
    db_size_bytes: int | None = None
    size_warning: bool = False

    @property
    def failed(self) -> list[CompanyOutcome]:
        return [o for o in self.outcomes if not o.success]

    @property
    def jobs_seen(self) -> int:
        return sum(o.jobs_count for o in self.outcomes)

    @property
    def new_payloads(self) -> int:
        return sum(o.new_payloads for o in self.outcomes)


class Collector:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        connectors: dict[str, Connector],
        *,
        environment: str = "development",
        request_delay_seconds: float = 1.0,
        db_size_limit_bytes: int = 1_000_000_000,
        db_size_warn_ratio: float = 0.8,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._sessions = session_factory
        self._connectors = connectors
        self._environment = environment
        self._delay = request_delay_seconds
        self._size_limit = db_size_limit_bytes
        self._warn_ratio = db_size_warn_ratio
        self._sleep = sleep

    # ------------------------------------------------------------------ run

    def run(self, companies: Iterable[Company]) -> RunSummary:
        companies = list(companies)
        run_id = self._start_run()
        log.info("run %s started: %d companies (%s)", run_id, len(companies), self._environment)

        summary = RunSummary(run_id=run_id, status="running")
        for i, company in enumerate(companies):
            if i > 0 and self._delay > 0:
                self._sleep(self._delay)  # be polite to the source
            outcome = self._collect_company(run_id, company)
            summary.outcomes.append(outcome)
            if outcome.success:
                log.info(
                    "  %-20s ok   jobs=%4d new_payloads=%4d",
                    outcome.company_key, outcome.jobs_count, outcome.new_payloads,
                )
            else:
                log.warning("  %-20s FAIL %s", outcome.company_key, outcome.error)

        ok = len(summary.outcomes) - len(summary.failed)
        if ok == 0:
            summary.status = "failed"
        elif summary.failed:
            summary.status = "partial"
        else:
            summary.status = "success"

        summary.db_size_bytes = self._db_size()
        if summary.db_size_bytes is not None:
            summary.size_warning = summary.db_size_bytes >= self._size_limit * self._warn_ratio
            if summary.size_warning:
                log.warning(
                    "DB size %.1f MB is above %d%% of the %.0f MB limit",
                    summary.db_size_bytes / 1e6, self._warn_ratio * 100, self._size_limit / 1e6,
                )

        self._finish_run(summary)
        log.info(
            "run %s finished: %s | companies ok=%d failed=%d | jobs seen=%d | new payloads=%d"
            " | db size=%s",
            run_id, summary.status, ok, len(summary.failed), summary.jobs_seen,
            summary.new_payloads,
            f"{summary.db_size_bytes / 1e6:.1f} MB" if summary.db_size_bytes else "?",
        )
        return summary

    # -------------------------------------------------------------- company

    def _collect_company(self, run_id: int, company: Company) -> CompanyOutcome:
        connector = self._connectors.get(company.ats)
        if connector is None:
            error = f"no connector for ATS '{company.ats}'"
            self._record_failed_fetch(run_id, company.ats, company.key, None, None, error)
            return CompanyOutcome(company.ats, company.key, success=False, error=error)

        source, key = connector.source, company.key
        started = time.monotonic()
        try:
            result = connector.fetch_jobs(company)
        except FetchError as e:
            duration = _ms_since(started)
            self._record_failed_fetch(run_id, source, key, e.http_status, duration, str(e))
            return CompanyOutcome(source, key, success=False, error=str(e))
        except Exception as e:  # unexpected bug in a connector: record it, keep going
            log.exception("unexpected error fetching %s/%s", source, key)
            duration = _ms_since(started)
            error = f"{type(e).__name__}: {e}"
            self._record_failed_fetch(run_id, source, key, None, duration, error)
            return CompanyOutcome(source, key, success=False, error=error)
        duration = _ms_since(started)

        # De-duplicate by ID inside one response, keep first occurrence.
        jobs_by_id: dict[str, dict[str, Any]] = {}
        for job in result.jobs:
            jobs_by_id.setdefault(connector.external_id(job), job)

        try:
            new_payloads = self._store_successful_fetch(
                run_id, source, key, result.http_status, duration, jobs_by_id
            )
        except Exception as e:  # e.g. DB storage limit reached: the fetch counts as failed (D-04)
            log.exception("failed to store data for %s/%s", source, key)
            error = f"storage failed: {type(e).__name__}: {e}"
            self._record_failed_fetch(run_id, source, key, result.http_status, duration, error)
            return CompanyOutcome(source, key, success=False, error=error)

        return CompanyOutcome(
            source, key, success=True, jobs_count=len(jobs_by_id), new_payloads=new_payloads
        )

    def _store_successful_fetch(
        self,
        run_id: int,
        source: str,
        key: str,
        http_status: int,
        duration_ms: int,
        jobs_by_id: dict[str, dict[str, Any]],
    ) -> int:
        hashes = {ext_id: content_hash(job) for ext_id, job in jobs_by_id.items()}

        with self._sessions.begin() as session:  # one transaction per company
            fetch = SourceFetch(
                run_id=run_id,
                source=source,
                company_key=key,
                success=True,
                http_status=http_status,
                duration_ms=duration_ms,
                jobs_count=len(jobs_by_id),
                seen_external_ids=sorted(jobs_by_id),
            )
            session.add(fetch)
            session.flush()  # get fetch.fetch_id

            known = {
                (ext_id, h)
                for ext_id, h in session.execute(
                    select(JobPayload.external_id, JobPayload.content_hash).where(
                        JobPayload.source == source,
                        JobPayload.company_key == key,
                        JobPayload.external_id.in_(list(jobs_by_id)),
                    )
                )
            }
            rows = [
                {
                    "source": source,
                    "company_key": key,
                    "external_id": ext_id,
                    "content_hash": hashes[ext_id],
                    "payload": jobs_by_id[ext_id],
                    "fetch_id": fetch.fetch_id,
                }
                for ext_id in jobs_by_id
                if (ext_id, hashes[ext_id]) not in known
            ]
            if rows:
                session.execute(
                    insert(JobPayload)
                    .values(rows)
                    .on_conflict_do_nothing(constraint="uq_job_payloads_version")
                )
            fetch.new_payloads = len(rows)
        return len(rows)

    def _record_failed_fetch(
        self,
        run_id: int,
        source: str,
        key: str,
        http_status: int | None,
        duration_ms: int | None,
        error: str,
    ) -> None:
        try:
            with self._sessions.begin() as session:
                session.add(
                    SourceFetch(
                        run_id=run_id,
                        source=source,
                        company_key=key,
                        success=False,
                        http_status=http_status,
                        duration_ms=duration_ms,
                        error=error[:2000],
                    )
                )
        except Exception:
            log.exception("could not even record the failed fetch for %s/%s", source, key)

    # ------------------------------------------------------------ run rows

    def _start_run(self) -> int:
        with self._sessions.begin() as session:
            run = IngestionRun(status="running", environment=self._environment)
            session.add(run)
            session.flush()
            return run.run_id

    def _finish_run(self, summary: RunSummary) -> None:
        stats = {
            "companies_total": len(summary.outcomes),
            "companies_ok": len(summary.outcomes) - len(summary.failed),
            "companies_failed": len(summary.failed),
            "failed_companies": [f"{o.source}/{o.company_key}" for o in summary.failed],
            "jobs_seen": summary.jobs_seen,
            "new_payloads": summary.new_payloads,
            "size_warning": summary.size_warning,
        }
        try:
            with self._sessions.begin() as session:
                run = session.get(IngestionRun, summary.run_id)
                assert run is not None
                run.status = summary.status
                run.finished_at = datetime.now(UTC)
                run.db_size_bytes = summary.db_size_bytes
                run.stats = stats
        except Exception:
            log.exception("could not update run %s", summary.run_id)

    def _db_size(self) -> int | None:
        try:
            with self._sessions() as session:
                return session.execute(
                    text("SELECT pg_database_size(current_database())")
                ).scalar_one()
        except Exception:
            log.exception("could not read DB size")
            return None


def _ms_since(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
