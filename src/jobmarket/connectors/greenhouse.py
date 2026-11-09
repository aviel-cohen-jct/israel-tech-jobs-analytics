"""Greenhouse public Job Board API connector.

Endpoint: GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true
Public, no authentication. Returns {"jobs": [...], "meta": {...}}.
"""

import logging
from typing import Any

import httpx
from tenacity import (
    Retrying,
    before_sleep_log,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from jobmarket.companies import Company
from jobmarket.connectors.base import Connector, FetchError, FetchResult

log = logging.getLogger(__name__)

BASE_URL = "https://boards-api.greenhouse.io/v1/boards"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class _RetryableError(Exception):
    def __init__(self, message: str, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status


class GreenhouseConnector(Connector):
    source = "greenhouse"

    def __init__(
        self,
        client: httpx.Client,
        *,
        max_attempts: int = 3,
        retry_wait_seconds: float = 2.0,
    ):
        self._client = client
        self._max_attempts = max_attempts
        self._retry_wait = retry_wait_seconds

    def fetch_jobs(self, company: Company) -> FetchResult:
        url = f"{BASE_URL}/{company.key}/jobs"
        retrying = Retrying(
            retry=retry_if_exception_type(_RetryableError),
            stop=stop_after_attempt(self._max_attempts),
            wait=wait_exponential(multiplier=self._retry_wait, max=30),
            before_sleep=before_sleep_log(log, logging.WARNING),
            reraise=True,
        )
        try:
            for attempt in retrying:
                with attempt:
                    return self._fetch_once(url)
        except _RetryableError as e:
            raise FetchError(
                f"gave up after {self._max_attempts} attempts: {e}", e.http_status
            ) from e
        raise AssertionError("unreachable")  # pragma: no cover

    def _fetch_once(self, url: str) -> FetchResult:
        try:
            response = self._client.get(url, params={"content": "true"})
        except httpx.TransportError as e:  # timeouts, connection errors
            raise _RetryableError(f"{type(e).__name__}: {e}") from e

        if response.status_code in RETRYABLE_STATUS:
            raise _RetryableError(f"HTTP {response.status_code}", response.status_code)
        if response.status_code != 200:
            raise FetchError(f"HTTP {response.status_code}", response.status_code)

        try:
            jobs = response.json()["jobs"]
        except (ValueError, KeyError, TypeError) as e:
            raise FetchError(f"unexpected response format: {e}", response.status_code) from e
        return FetchResult(http_status=response.status_code, jobs=jobs)

    def external_id(self, job: dict[str, Any]) -> str:
        return str(job["id"])
