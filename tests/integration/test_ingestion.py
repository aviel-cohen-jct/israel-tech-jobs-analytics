"""Collector tests against a real PostgreSQL, with a fake connector (no network)."""

import pytest
from sqlalchemy import func, select

from jobmarket.companies import Company
from jobmarket.connectors.base import FetchError
from jobmarket.db.models import IngestionRun, JobPayload, SourceFetch
from jobmarket.ingestion import Collector

pytestmark = pytest.mark.integration


def company(key: str) -> Company:
    return Company(name=key, ats="greenhouse", board_token=key)


def job(id_: int, title: str = "Backend Engineer") -> dict:
    return {"id": id_, "title": title, "location": {"name": "Tel Aviv"}}


@pytest.fixture
def collector(session_factory, fake):
    return Collector(session_factory, {"greenhouse": fake}, request_delay_seconds=0)


def count(session_factory, model) -> int:
    with session_factory() as s:
        return s.execute(select(func.count()).select_from(model)).scalar_one()


def test_first_run_stores_everything(collector, fake, session_factory):
    fake.jobs["acme"] = [job(1), job(2)]

    summary = collector.run([company("acme")])

    assert summary.status == "success"
    assert summary.new_payloads == 2
    assert count(session_factory, JobPayload) == 2
    with session_factory() as s:
        fetch = s.execute(select(SourceFetch)).scalar_one()
        assert fetch.success is True
        assert fetch.jobs_count == 2
        assert fetch.seen_external_ids == ["1", "2"]


def test_unchanged_jobs_are_not_stored_again(collector, fake, session_factory):
    """D-12: a job that did not change is recorded as seen, but its payload is not duplicated."""
    fake.jobs["acme"] = [job(1), job(2)]
    collector.run([company("acme")])
    second = collector.run([company("acme")])

    assert second.new_payloads == 0
    assert count(session_factory, JobPayload) == 2  # still 2
    assert count(session_factory, SourceFetch) == 2  # but both fetches are recorded


def test_changed_and_new_jobs_are_stored(collector, fake, session_factory):
    fake.jobs["acme"] = [job(1), job(2)]
    collector.run([company("acme")])

    # job 1 changed its title, job 2 disappeared, job 3 is new
    fake.jobs["acme"] = [job(1, "Senior Backend Engineer"), job(3)]
    summary = collector.run([company("acme")])

    assert summary.new_payloads == 2  # new version of 1 + job 3
    assert count(session_factory, JobPayload) == 4
    with session_factory() as s:
        newest_first = select(SourceFetch).order_by(SourceFetch.fetch_id.desc())
        last = s.execute(newest_first).scalars().first()
        assert last.seen_external_ids == ["1", "3"]  # job 2 not seen: ETL can close it later


def test_one_company_failing_does_not_stop_the_run(collector, fake, session_factory):
    fake.jobs["broken"] = FetchError("HTTP 503", http_status=503)
    fake.jobs["acme"] = [job(1)]

    summary = collector.run([company("broken"), company("acme")])

    assert summary.status == "partial"
    assert [o.company_key for o in summary.failed] == ["broken"]
    assert count(session_factory, JobPayload) == 1
    with session_factory() as s:
        failed = s.execute(select(SourceFetch).where(SourceFetch.success.is_(False))).scalar_one()
        assert failed.company_key == "broken"
        assert failed.http_status == 503
        assert failed.seen_external_ids is None  # a failed fetch never claims jobs are gone


def test_a_bug_in_a_connector_does_not_stop_the_run(collector, fake, session_factory):
    """Not a network error but an unexpected exception: recorded, and the run goes on."""
    fake.jobs["buggy"] = RuntimeError("unexpected field type")
    fake.jobs["acme"] = [job(1)]

    summary = collector.run([company("buggy"), company("acme")])

    assert summary.status == "partial"
    assert count(session_factory, JobPayload) == 1
    with session_factory() as s:
        failed = s.execute(select(SourceFetch).where(SourceFetch.success.is_(False))).scalar_one()
        assert failed.company_key == "buggy"
        assert failed.error == "RuntimeError: unexpected field type"


def test_storage_failure_counts_as_a_failed_fetch(collector, fake, session_factory, monkeypatch):
    """E.g. Neon's storage limit (D-04, Q-05). The source answered, but nothing was saved."""
    fake.jobs["acme"] = [job(1), job(2)]

    def storage_full(*args, **kwargs):
        raise RuntimeError("project size limit (512 MB) has been exceeded")

    monkeypatch.setattr(collector, "_store_successful_fetch", storage_full)
    summary = collector.run([company("acme")])

    assert summary.status == "failed"  # exit code 1: GitHub emails
    assert count(session_factory, JobPayload) == 0
    with session_factory() as s:
        fetch = s.execute(select(SourceFetch)).scalar_one()
        assert not fetch.success
        assert fetch.http_status == 200  # the source itself was fine
        assert fetch.error.startswith("storage failed: RuntimeError")
        # Most important: a fetch we could not save never says the jobs are gone,
        # so the clean layer will not close them.
        assert fetch.seen_external_ids is None


def test_all_companies_failing_marks_run_failed(collector, fake, session_factory):
    fake.jobs["broken"] = FetchError("HTTP 500", http_status=500)
    summary = collector.run([company("broken")])
    assert summary.status == "failed"


def test_run_row_is_completed_with_stats_and_db_size(collector, fake, session_factory):
    fake.jobs["acme"] = [job(1)]
    summary = collector.run([company("acme")])

    with session_factory() as s:
        run = s.get(IngestionRun, summary.run_id)
        assert run.status == "success"
        assert run.finished_at is not None
        assert run.db_size_bytes and run.db_size_bytes > 0
        assert run.stats["jobs_seen"] == 1
        assert run.stats["companies_failed"] == 0


def test_size_warning_when_db_is_near_limit(session_factory, fake):
    fake.jobs["acme"] = [job(1)]
    tiny_limit = Collector(
        session_factory, {"greenhouse": fake}, request_delay_seconds=0, db_size_limit_bytes=1
    )
    summary = tiny_limit.run([company("acme")])
    assert summary.size_warning is True


def test_duplicate_ids_in_one_response_are_stored_once(collector, fake, session_factory):
    fake.jobs["acme"] = [job(1), job(1)]
    summary = collector.run([company("acme")])
    assert summary.outcomes[0].jobs_count == 1
    assert count(session_factory, JobPayload) == 1
