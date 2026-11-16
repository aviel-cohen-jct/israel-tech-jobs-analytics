"""Greenhouse public Job Board API connector.

Endpoint: GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true
Public, no authentication. Returns {"jobs": [...], "meta": {...}}.
"""

from typing import Any

from jobmarket.companies import Company
from jobmarket.connectors.http import JsonApiConnector

BASE_URL = "https://boards-api.greenhouse.io/v1/boards"


class GreenhouseConnector(JsonApiConnector):
    source = "greenhouse"

    def url(self, company: Company) -> str:
        return f"{BASE_URL}/{company.key}/jobs"

    def params(self) -> dict[str, str]:
        return {"content": "true"}  # include the job description

    def extract_jobs(self, data: Any) -> list[dict[str, Any]]:
        return data["jobs"]

    def external_id(self, job: dict[str, Any]) -> str:
        return str(job["id"])
