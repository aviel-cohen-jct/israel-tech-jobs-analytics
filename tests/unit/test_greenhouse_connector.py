"""Greenhouse connector tests. No real network: respx intercepts HTTP calls."""

import json
from pathlib import Path

import httpx
import pytest
import respx

from jobmarket.companies import Company
from jobmarket.connectors import FetchError, GreenhouseConnector

FIXTURE = json.loads(
    (Path(__file__).parent.parent / "fixtures" / "greenhouse_jobs.json").read_text(encoding="utf-8")
)
COMPANY = Company(name="Nanit", ats="greenhouse", board_token="nanit")
URL = "https://boards-api.greenhouse.io/v1/boards/nanit/jobs"


@pytest.fixture
def connector():
    with httpx.Client() as client:
        # retry_wait_seconds=0 so retry tests don't actually wait
        yield GreenhouseConnector(client, max_attempts=3, retry_wait_seconds=0)


@respx.mock
def test_returns_jobs_from_real_response_shape(connector):
    route = respx.get(URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    result = connector.fetch_jobs(COMPANY)

    assert result.http_status == 200
    assert len(result.jobs) == 2
    assert route.calls.last.request.url.params["content"] == "true"
    assert connector.external_id(result.jobs[0]) == "6217971004"


@respx.mock
def test_retries_temporary_errors_then_succeeds(connector):
    route = respx.get(URL).mock(
        side_effect=[
            httpx.Response(503),
            httpx.ConnectTimeout("timeout"),
            httpx.Response(200, json=FIXTURE),
        ]
    )
    result = connector.fetch_jobs(COMPANY)
    assert len(result.jobs) == 2
    assert route.call_count == 3


@respx.mock
def test_gives_up_after_max_attempts(connector):
    route = respx.get(URL).mock(return_value=httpx.Response(503))
    with pytest.raises(FetchError, match="gave up after 3 attempts") as exc:
        connector.fetch_jobs(COMPANY)
    assert exc.value.http_status == 503
    assert route.call_count == 3


@respx.mock
def test_does_not_retry_permanent_errors(connector):
    route = respx.get(URL).mock(return_value=httpx.Response(404))
    with pytest.raises(FetchError) as exc:
        connector.fetch_jobs(COMPANY)
    assert exc.value.http_status == 404
    assert route.call_count == 1


@respx.mock
def test_unexpected_response_format_is_an_error(connector):
    respx.get(URL).mock(return_value=httpx.Response(200, json={"something": "else"}))
    with pytest.raises(FetchError, match="unexpected response format"):
        connector.fetch_jobs(COMPANY)
