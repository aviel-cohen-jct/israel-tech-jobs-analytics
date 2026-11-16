"""Shared base for connectors that read a public JSON job-board API over HTTP.

What every such API needs is the same: a GET request, retries on temporary errors
(timeouts, 429, 5xx) with growing waits, and clear errors otherwise.
Each ATS subclass only says where to send the request and where the jobs are in the answer.
"""

import logging
from abc import abstractmethod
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

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class _RetryableError(Exception):
    def __init__(self, message: str, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status


class JsonApiConnector(Connector):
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

    # ------------------------------------------------------------ what each ATS defines

    @abstractmethod
    def url(self, company: Company) -> str:
        """The URL of the company's job list."""

    def params(self) -> dict[str, str]:
        """Query parameters for the request."""
        return {}

    @abstractmethod
    def extract_jobs(self, data: Any) -> list[dict[str, Any]]:
        """The list of jobs inside the parsed JSON answer. Raise KeyError/TypeError if absent."""

    # ------------------------------------------------------------ shared logic

    def fetch_jobs(self, company: Company) -> FetchResult:
        url = self.url(company)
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
            response = self._client.get(url, params=self.params())
        except httpx.TransportError as e:  # timeouts, connection errors
            raise _RetryableError(f"{type(e).__name__}: {e}") from e

        if response.status_code in RETRYABLE_STATUS:
            raise _RetryableError(f"HTTP {response.status_code}", response.status_code)
        if response.status_code != 200:
            raise FetchError(f"HTTP {response.status_code}", response.status_code)

        try:
            jobs = self.extract_jobs(response.json())
        except (ValueError, KeyError, TypeError) as e:
            raise FetchError(f"unexpected response format: {e}", response.status_code) from e
        return FetchResult(http_status=response.status_code, jobs=jobs)
