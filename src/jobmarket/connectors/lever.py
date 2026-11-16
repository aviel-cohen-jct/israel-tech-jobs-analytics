"""Lever public Postings API connector.

Endpoint: GET https://api.lever.co/v0/postings/{site}?mode=json
Public, no authentication: "all job postings in the published state are publicly viewable"
(https://github.com/lever/postings-api). The answer is the list of postings itself.
"""

from typing import Any

from jobmarket.companies import Company
from jobmarket.connectors.http import JsonApiConnector

BASE_URL = "https://api.lever.co/v0/postings"


class LeverConnector(JsonApiConnector):
    source = "lever"

    def url(self, company: Company) -> str:
        return f"{BASE_URL}/{company.key}"

    def params(self) -> dict[str, str]:
        return {"mode": "json"}

    def extract_jobs(self, data: Any) -> list[dict[str, Any]]:
        if not isinstance(data, list):  # e.g. {"ok": false, "error": "..."}
            raise TypeError(f"expected a list of postings, got {type(data).__name__}")
        return data

    def external_id(self, job: dict[str, Any]) -> str:
        return str(job["id"])
