"""Common interface for all ATS connectors.

A connector knows how to fetch the job list of one company from one ATS,
and how to read the job's ID. It knows nothing about the database.
Adding a new ATS = writing a new class that implements this interface (SRS: Extensibility).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from jobmarket.companies import Company


class FetchError(Exception):
    """The fetch failed. http_status is set when the server answered with an error code."""

    def __init__(self, message: str, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status


@dataclass
class FetchResult:
    http_status: int
    jobs: list[dict[str, Any]]


class Connector(ABC):
    source: str  # e.g. "greenhouse"

    @abstractmethod
    def fetch_jobs(self, company: Company) -> FetchResult:
        """Return all currently open jobs of the company, as raw dicts. Raises FetchError."""

    @abstractmethod
    def external_id(self, job: dict[str, Any]) -> str:
        """The job's ID inside the ATS."""
