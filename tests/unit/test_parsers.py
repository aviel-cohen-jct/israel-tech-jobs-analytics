"""Parsing real Greenhouse payloads (tests/fixtures/greenhouse_jobs.json, two Nanit jobs)."""

import json
from datetime import UTC, datetime
from pathlib import Path

from jobmarket.processing.parsers import parse_datetime, parse_greenhouse

FIXTURE = Path(__file__).parent.parent / "fixtures" / "greenhouse_jobs.json"


def load_jobs() -> list[dict]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["jobs"]


def test_parse_greenhouse_job():
    record = parse_greenhouse(load_jobs()[0])

    assert record is not None
    assert record.title == "Backend Platform Team Leader"  # trailing space removed
    assert record.location_raw == "Ramat Gan (Hybrid)"
    assert record.department == "Research & Development"
    assert record.url == "https://www.nanit.com/pages/careers?gh_jid=6217971004"
    # 2026-10-06T05:44:26-04:00 is 09:44:26 UTC
    assert record.published_at == datetime(2026, 10, 6, 9, 44, 26, tzinfo=UTC)
    assert record.description_text is not None
    assert record.description_text.startswith("Nanit is moving families")
    assert "<" not in record.description_text and "&lt;" not in record.description_text


def test_job_without_title_is_rejected():
    job = load_jobs()[0] | {"title": "  "}
    assert parse_greenhouse(job) is None


def test_missing_optional_fields():
    record = parse_greenhouse({"id": 1, "title": "QA Engineer"})
    assert record is not None
    assert record.location_raw is None
    assert record.department is None
    assert record.description_text is None
    assert record.published_at is None


def test_parse_datetime_rejects_bad_values():
    assert parse_datetime("not a date") is None
    assert parse_datetime("2026-10-06T05:44:26") is None  # no time zone
    assert parse_datetime(None) is None
