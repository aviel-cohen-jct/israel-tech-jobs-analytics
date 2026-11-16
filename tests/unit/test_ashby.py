"""Ashby connector and parser tests, on a trimmed real response (tests/fixtures/ashby_jobs.json).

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
from jobmarket.connectors import AshbyConnector, FetchError
from jobmarket.processing.locations import LocationMatcher, load_cities
from jobmarket.processing.parsers import parse_ashby

FIXTURE = json.loads(
    (Path(__file__).parent.parent / "fixtures" / "ashby_jobs.json").read_text(encoding="utf-8")
)
COMPANY = Company(name="Lemonade", ats="ashby", board="lemonade")
URL = "https://api.ashbyhq.com/posting-api/job-board/lemonade"


@pytest.fixture
def connector():
    with httpx.Client() as client:
        yield AshbyConnector(client, max_attempts=3, retry_wait_seconds=0)


def israeli_job() -> dict:
    return copy.deepcopy(FIXTURE["jobs"][0])  # Lemonade, "TLV"


def multi_location_job() -> dict:
    return copy.deepcopy(FIXTURE["jobs"][1])  # Semperis: Austin + Dallas, Hoboken


# ------------------------------------------------------------------ connector


@respx.mock
def test_returns_jobs_from_real_response_shape(connector):
    respx.get(URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    result = connector.fetch_jobs(COMPANY)

    assert result.http_status == 200
    assert len(result.jobs) == 2
    assert connector.external_id(result.jobs[0]) == "9a6153da-639d-413e-b9bf-68ebf5f8c269"


@respx.mock
def test_unlisted_jobs_are_not_collected(connector):
    """isListed = false: reachable only by direct link, the company did not publish it (D-18)."""
    hidden = israeli_job() | {"id": "hidden-1", "isListed": False}
    respx.get(URL).mock(return_value=httpx.Response(200, json={"jobs": [israeli_job(), hidden]}))

    jobs = connector.fetch_jobs(COMPANY).jobs

    assert [connector.external_id(j) for j in jobs] == ["9a6153da-639d-413e-b9bf-68ebf5f8c269"]


@respx.mock
def test_retries_temporary_errors_then_succeeds(connector):
    route = respx.get(URL).mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=FIXTURE)]
    )
    assert len(connector.fetch_jobs(COMPANY).jobs) == 2
    assert route.call_count == 2


@respx.mock
def test_unknown_board_is_a_fetch_error(connector):
    respx.get(URL).mock(return_value=httpx.Response(404))
    with pytest.raises(FetchError) as err:
        connector.fetch_jobs(COMPANY)
    assert err.value.http_status == 404


# ------------------------------------------------------------------ parser


def test_parse_israeli_job():
    record = parse_ashby(israeli_job())

    assert record is not None
    assert record.title == "Senior Backend Engineer"
    # "TLV" alone is vague; the structured address is added to it.
    assert record.location_raw == "TLV (Tel Aviv, Israel)"
    assert record.department == "Engineering"
    assert record.url == "https://jobs.ashbyhq.com/Lemonade/9a6153da-639d-413e-b9bf-68ebf5f8c269"
    assert record.published_at == datetime(2025, 2, 4, 8, 47, 42, 681000, tzinfo=UTC)
    assert record.description_text is not None
    assert record.description_text.startswith("We’re looking for a senior-level backend engineer")
    assert "\n\n" not in record.description_text  # empty lines removed


def test_secondary_locations_are_kept():
    record = parse_ashby(multi_location_job())
    assert record is not None
    assert record.location_raw is not None
    assert record.location_raw.startswith("Austin")
    assert "Dallas, TX" in record.location_raw and "Hoboken, NJ" in record.location_raw


def test_israel_only_as_secondary_location_counts_as_israeli():
    job = multi_location_job()
    job["secondaryLocations"].append(
        {"location": "Tel Aviv", "address": {"postalAddress": {"addressCountry": "Israel"}}}
    )
    record = parse_ashby(job)
    matcher = LocationMatcher(load_cities())

    assert record is not None
    assert matcher.is_israel(record.location_raw)
    city = matcher.match(record.location_raw)
    assert city is not None and city.city == "Tel Aviv-Yafo"  # the Israeli city, not Austin


def test_non_israeli_job_is_not_israeli():
    record = parse_ashby(multi_location_job())
    assert record is not None
    assert not LocationMatcher(load_cities()).is_israel(record.location_raw)


def test_job_without_title_is_rejected():
    assert parse_ashby(israeli_job() | {"title": " "}) is None


def test_html_description_is_used_when_plain_is_missing():
    job = israeli_job() | {
        "descriptionPlain": None,
        "descriptionHtml": "<p>We use <b>Python</b></p>",
    }
    record = parse_ashby(job)
    assert record is not None
    assert record.description_text == "We use Python"
