"""Lever connector and parser tests, on a trimmed real response (tests/fixtures/lever_jobs.json).

No real network: respx intercepts HTTP calls.
"""

import copy
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
import respx

from jobmarket.companies import Company
from jobmarket.connectors import FetchError, LeverConnector
from jobmarket.processing.locations import LocationMatcher, load_cities
from jobmarket.processing.parsers import parse_lever

FIXTURE = json.loads(
    (Path(__file__).parent.parent / "fixtures" / "lever_jobs.json").read_text(encoding="utf-8")
)
COMPANY = Company(name="Cloudinary", ats="lever", board="cloudinary")
URL = "https://api.lever.co/v0/postings/cloudinary"


@pytest.fixture
def connector():
    with httpx.Client() as client:
        yield LeverConnector(client, max_attempts=3, retry_wait_seconds=0)


def real_job() -> dict:
    return copy.deepcopy(FIXTURE[0])  # Cloudinary, "Product Operations Lead", Israel


# ------------------------------------------------------------------ connector


@respx.mock
def test_answer_is_the_list_itself(connector):
    route = respx.get(URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    result = connector.fetch_jobs(COMPANY)

    assert len(result.jobs) == 1
    assert route.calls.last.request.url.params["mode"] == "json"
    assert connector.external_id(result.jobs[0]) == "7f3812ca-d4c6-4d7f-acb0-9206c2984a64"


@respx.mock
def test_error_object_instead_of_list_is_a_fetch_error(connector):
    respx.get(URL).mock(return_value=httpx.Response(200, json={"ok": False, "error": "nope"}))
    with pytest.raises(FetchError, match="unexpected response format"):
        connector.fetch_jobs(COMPANY)


@respx.mock
def test_unknown_site_is_a_fetch_error(connector):
    respx.get(URL).mock(return_value=httpx.Response(404))
    with pytest.raises(FetchError) as err:
        connector.fetch_jobs(COMPANY)
    assert err.value.http_status == 404


# ------------------------------------------------------------------ parser


def test_parse_real_job():
    record = parse_lever(real_job())

    assert record is not None
    assert record.title == "Product Operations Lead"  # Lever calls the title "text"
    assert record.location_raw == "Israel"
    assert record.department == "CTO"
    assert record.url == "https://jobs.lever.co/cloudinary/7f3812ca-d4c6-4d7f-acb0-9206c2984a64"
    assert record.published_at == datetime(2026, 9, 10, 8, 22, 9, 933000, tzinfo=UTC)


def test_description_includes_the_lists():
    """The requirements live in "lists" (HTML); they must be part of the description."""
    job = real_job()
    record = parse_lever(job)
    assert record is not None and record.description_text is not None
    for section in job["lists"]:
        assert section["text"].strip() in record.description_text  # the list's heading
    assert "<li>" not in record.description_text


def test_requirements_list_reaches_the_description():
    job = real_job() | {
        "lists": [{"text": "What You Need", "content": "<li>5+ years of Python and Kafka</li>"}]
    }
    record = parse_lever(job)
    assert record is not None and record.description_text is not None
    assert "5+ years of Python and Kafka" in record.description_text


def test_country_code_makes_a_city_israeli():
    job = real_job()
    job["categories"] = {"location": "Tel Aviv", "allLocations": ["Tel Aviv"]}
    record = parse_lever(job)
    matcher = LocationMatcher(load_cities())

    assert record is not None
    assert record.location_raw == "Tel Aviv (Israel)"
    city = matcher.match(record.location_raw)
    assert city is not None and city.city == "Tel Aviv-Yafo"


def test_all_locations_are_kept():
    job = real_job() | {"country": "US"}
    job["categories"] = {"location": "London", "allLocations": ["London", "Tel Aviv"]}
    record = parse_lever(job)
    assert record is not None
    assert record.location_raw == "London; Tel Aviv"
    assert LocationMatcher(load_cities()).is_israel(record.location_raw)


def test_country_code_belongs_to_the_primary_location_only():
    job = real_job()
    job["categories"] = {"location": "Tel Aviv", "allLocations": ["Tel Aviv", "London"]}
    record = parse_lever(job)
    assert record is not None
    assert record.location_raw == "Tel Aviv (Israel); London"  # not "...; London (Israel)"


def test_job_without_title_is_rejected():
    assert parse_lever(real_job() | {"text": ""}) is None
