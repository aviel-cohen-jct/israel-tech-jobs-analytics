"""Ashby public Job Posting API connector.

Endpoint: GET https://api.ashbyhq.com/posting-api/job-board/{job_board_name}
Public, no authentication (https://developers.ashbyhq.com/docs/public-job-posting-api).
Returns {"apiVersion": "1", "jobs": [...]}.

Jobs with isListed = false are reachable only by a direct link: the company chose not to
list them publicly, so they are dropped here and never stored (SRS D-18).
"""

from typing import Any

from jobmarket.companies import Company
from jobmarket.connectors.http import JsonApiConnector

BASE_URL = "https://api.ashbyhq.com/posting-api/job-board"


class AshbyConnector(JsonApiConnector):
    source = "ashby"

    def url(self, company: Company) -> str:
        return f"{BASE_URL}/{company.key}"

    def extract_jobs(self, data: Any) -> list[dict[str, Any]]:
        return [job for job in data["jobs"] if job.get("isListed", True)]

    def external_id(self, job: dict[str, Any]) -> str:
        return str(job["id"])
