"""ETL: raw layer -> clean layer (SRS 4.3, D-03, D-04, D-05, D-14, D-15).

Collection runs are processed one at a time, in run_id order. clean.etl_state remembers the
last processed run, so a daily transform only processes the new runs, and --rebuild wipes the
clean layer and replays every run from the first one. Both paths run the same code.

Rules that make the rebuild give the same result as daily processing:
- Every timestamp comes from the collection run (run.started_at), never from the clock.
- Lifecycle is decided only from each fetch's seen_external_ids.

Per run, per company (only fetches that succeeded, D-04):
- Job in the list with a new raw version  -> parse it; insert or update it if it is in Israel.
- Job in the list, no new version         -> mark seen (last_seen_at); reopen if it was closed.
- Active job missing from the list         -> close it (is_active = false, closed_at).
A failed fetch is skipped entirely, so a failure never closes jobs.

Rules fingerprint: a hash of the rules (cities, roles, ETL_VERSION) is stored in etl_state.
If it differs from the current rules, the transform does a full rebuild by itself, so a rule
change in a YAML file is applied to all history, also in production. When the Python logic
changes in a way that changes results, bump ETL_VERSION.

Known limitation: if a job's content changes A -> B -> back to A, the raw layer does not store
A again (it already has that version, D-12), so the clean row keeps B until the next change.
"""

import hashlib
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, fields
from datetime import datetime

from sqlalchemy import delete, exists, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from jobmarket.db.models import (
    CleanCompany,
    CleanTechnology,
    EtlState,
    IngestionRun,
    Job,
    JobPayload,
    JobTechnology,
    Location,
    SourceFetch,
)
from jobmarket.processing.locations import City, LocationMatcher
from jobmarket.processing.parsers import PARSERS, JobRecord
from jobmarket.processing.roles import RoleClassifier, RolesConfig
from jobmarket.processing.technologies import TechnologiesConfig, TechnologyExtractor

log = logging.getLogger(__name__)

# Bump when a code change (not a YAML change) changes the clean data, to force a rebuild.
ETL_VERSION = 2


@dataclass
class TransformCounts:
    runs: int = 0
    inserted: int = 0  # new Israeli jobs
    updated: int = 0  # existing jobs whose content changed
    closed: int = 0
    reopened: int = 0
    removed: int = 0  # job's new version is no longer in Israel
    rejected: int = 0  # payload could not be parsed (e.g. no title)
    unknown_city: int = 0  # Israeli, but the city is not in locations.yaml
    unclassified_role: int = 0  # no rule in roles.yaml matched the title
    technology_links: int = 0  # (job, technology) pairs written

    def add(self, other: "TransformCounts") -> None:
        for f in fields(self):
            setattr(self, f.name, getattr(self, f.name) + getattr(other, f.name))


@dataclass
class ReferenceIds:
    """Names -> database ids of the dictionary tables, for one transaction."""

    city_ids: dict[str, int]
    tech_ids: dict[str, int]


class Transformer:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        *,
        cities: list[City],
        roles: RolesConfig,
        technologies: TechnologiesConfig,
        company_names: dict[tuple[str, str], str] | None = None,
        parsers: dict[str, Callable[[dict], JobRecord | None]] | None = None,
    ):
        self._session_factory = session_factory
        self._cities = cities
        self._matcher = LocationMatcher(cities)
        self._classifier = RoleClassifier(roles)
        self._technologies = technologies
        self._extractor = TechnologyExtractor(technologies)
        rules = {
            "etl_version": ETL_VERSION,
            "cities": [c.model_dump() for c in cities],
            "roles": roles.model_dump(),
            "technologies": technologies.model_dump(),
        }
        self.rules_fingerprint = hashlib.sha256(
            json.dumps(rules, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        self._company_names = company_names or {}  # (source, company_key) -> display name
        self._parsers = parsers or PARSERS

    # ---------------------------------------------------------------- public

    def run(self, *, rebuild: bool = False) -> TransformCounts:
        total = TransformCounts()
        if rebuild:
            # One transaction for the whole rebuild: readers never see a half-empty clean layer.
            with self._session_factory.begin() as s:
                s.execute(
                    text(
                        "TRUNCATE clean.job_technologies, clean.jobs, clean.companies, "
                        "clean.locations, clean.technologies, clean.etl_state "
                        "RESTART IDENTITY CASCADE"
                    )
                )
                ref = self._sync_reference(s)
                for run in self._pending_runs(s, after=0):
                    total.add(self._process_run(s, run, ref))
            log.info("rebuild done: %s", total)
            return total

        with self._session_factory.begin() as s:
            state = s.get(EtlState, 1)
            rules_changed = state is not None and state.rules_fingerprint != self.rules_fingerprint
            if not rules_changed:
                self._sync_reference(s)
                last = state.last_run_id if state else 0
                pending = [r.run_id for r in self._pending_runs(s, after=last)]
        if rules_changed:
            log.info("rules changed since the last transform (YAML or ETL_VERSION): rebuilding")
            return self.run(rebuild=True)
        if not pending:
            log.info("nothing to transform: all collection runs are already processed")
        # One transaction per run: if something fails, the processed runs stay done
        # and the next transform continues from the failed run.
        for run_id in pending:
            with self._session_factory.begin() as s:
                run = s.get_one(IngestionRun, run_id)
                total.add(self._process_run(s, run, self._load_reference(s)))
        log.info("transform done: %s", total)
        return total

    # ---------------------------------------------------------------- steps

    def _sync_reference(self, s: Session) -> ReferenceIds:
        """Insert / update cities and technologies from the YAML files."""
        for c in self._cities:
            stmt = insert(Location).values(city=c.city, region=c.region)
            s.execute(
                stmt.on_conflict_do_update(
                    index_elements=[Location.city], set_={"region": stmt.excluded.region}
                )
            )
        for tech in self._technologies.technologies:
            stmt = insert(CleanTechnology).values(name=tech.name, category=tech.category)
            s.execute(
                stmt.on_conflict_do_update(
                    index_elements=[CleanTechnology.name],
                    set_={"category": stmt.excluded.category},
                )
            )
        return self._load_reference(s)

    def _load_reference(self, s: Session) -> ReferenceIds:
        return ReferenceIds(
            city_ids={loc.city: loc.location_id for loc in s.scalars(select(Location))},
            tech_ids={t.name: t.technology_id for t in s.scalars(select(CleanTechnology))},
        )

    def _pending_runs(self, s: Session, *, after: int) -> list[IngestionRun]:
        # Only finished runs. A run that never finished (the collector crashed) is skipped:
        # its fetches may be incomplete.
        return list(
            s.scalars(
                select(IngestionRun)
                .where(IngestionRun.run_id > after, IngestionRun.finished_at.is_not(None))
                .order_by(IngestionRun.run_id)
            )
        )

    def _process_run(
        self, s: Session, run: IngestionRun, ref: ReferenceIds
    ) -> TransformCounts:
        counts = TransformCounts(runs=1)
        fetches = s.scalars(
            select(SourceFetch)
            .where(SourceFetch.run_id == run.run_id, SourceFetch.success.is_(True))
            .order_by(SourceFetch.fetch_id)
        )
        for fetch in fetches:
            self._process_fetch(s, fetch, run.started_at, ref, counts)

        state = s.get(EtlState, 1)
        if state is None:
            state = EtlState(id=1)
            s.add(state)
        state.last_run_id = run.run_id
        state.rules_fingerprint = self.rules_fingerprint
        s.flush()
        log.info("run %d (%s): %s", run.run_id, run.started_at, counts)
        return counts

    def _process_fetch(
        self,
        s: Session,
        fetch: SourceFetch,
        t: datetime,
        ref: ReferenceIds,
        counts: TransformCounts,
    ) -> None:
        parse = self._parsers.get(fetch.source)
        if parse is None:
            log.warning("no parser for source %r, skipping %s", fetch.source, fetch.company_key)
            return

        company_id = self._company_id(s, fetch.source, fetch.company_key)
        first_fetch = not s.scalar(
            select(
                exists().where(
                    SourceFetch.source == fetch.source,
                    SourceFetch.company_key == fetch.company_key,
                    SourceFetch.success.is_(True),
                    SourceFetch.run_id < fetch.run_id,
                )
            )
        )
        seen = set(fetch.seen_external_ids or [])
        company_jobs = s.scalars(select(Job).where(Job.company_id == company_id))
        jobs = {j.external_id: j for j in company_jobs}

        # 1. Jobs with a new raw version in this fetch (new jobs, or content changed).
        handled: set[str] = set()
        for payload in s.scalars(select(JobPayload).where(JobPayload.fetch_id == fetch.fetch_id)):
            ext_id = payload.external_id
            handled.add(ext_id)
            job = jobs.get(ext_id)
            record = parse(payload.payload)
            if record is None:
                counts.rejected += 1
                log.warning("rejected %s/%s: no title", fetch.company_key, ext_id)
                if job is not None:
                    self._mark_seen(job, t, counts)
                continue
            if not self._matcher.is_israel(record.location_raw):
                if job is not None:  # moved out of Israel (its technology links go with it)
                    s.delete(job)
                    del jobs[ext_id]
                    counts.removed += 1
                continue

            city = self._matcher.match(record.location_raw)
            if city is None:
                counts.unknown_city += 1
            if job is None:
                job = Job(
                    company_id=company_id,
                    external_id=ext_id,
                    first_seen_at=t,
                    last_seen_at=t,
                    is_active=True,
                    seen_in_first_run=first_fetch,
                )
                s.add(job)
                jobs[ext_id] = job
                counts.inserted += 1
            else:
                self._mark_seen(job, t, counts)
                counts.updated += 1
            job.title = record.title
            job.location_raw = record.location_raw
            job.location_id = ref.city_ids[city.city] if city else None
            job.department = record.department
            job.description_text = record.description_text
            job.url = record.url
            job.published_at = record.published_at
            role = self._classifier.classify(record.title)
            if not role.classified:
                counts.unclassified_role += 1
            job.role_category = role.role_category
            job.is_tech = role.is_tech
            job.seniority = role.seniority
            job.employment_type = role.employment_type
            job.content_hash = payload.content_hash
            job.content_updated_at = t
            self._set_technologies(s, job, record, ref, counts)

        # 2. Jobs seen again without changes. Jobs not in clean are outside Israel: ignored.
        for ext_id in seen - handled:
            job = jobs.get(ext_id)
            if job is not None:
                self._mark_seen(job, t, counts)

        # 3. Active jobs that are no longer listed: closed (this fetch succeeded, D-04).
        for job in jobs.values():
            if job.is_active and job.external_id not in seen:
                job.is_active = False
                job.closed_at = t
                counts.closed += 1

    def _set_technologies(
        self, s: Session, job: Job, record: JobRecord, ref: ReferenceIds, counts: TransformCounts
    ) -> None:
        """Replace the job's technology links with the ones in its current title + description."""
        s.flush()  # a new job gets its job_id here
        s.execute(delete(JobTechnology).where(JobTechnology.job_id == job.job_id))
        names = self._extractor.extract(f"{record.title}\n{record.description_text or ''}")
        if names:
            s.execute(
                insert(JobTechnology),
                [{"job_id": job.job_id, "technology_id": ref.tech_ids[n]} for n in sorted(names)],
            )
            counts.technology_links += len(names)

    def _mark_seen(self, job: Job, t: datetime, counts: TransformCounts) -> None:
        job.last_seen_at = t
        if not job.is_active:
            job.is_active = True
            job.closed_at = None
            counts.reopened += 1
            log.info("reopened job %s (job_id %s)", job.external_id, job.job_id)

    def _company_id(self, s: Session, source: str, company_key: str) -> int:
        name = self._company_names.get((source, company_key), company_key)
        stmt = insert(CleanCompany).values(source=source, company_key=company_key, name=name)
        return s.execute(
            stmt.on_conflict_do_update(
                constraint="uq_companies_source_key", set_={"name": stmt.excluded.name}
            ).returning(CleanCompany.company_id)
        ).scalar_one()
