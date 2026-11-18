"""/analytics/... endpoints, on the small world of test_analytics.py.

The numbers themselves are tested on the views; here we check that each endpoint reads the
right view, orders it, applies its parameters and returns the documented shape.

Runs on Nov 10 (first) and Nov 16 (the last one processed: "today").

    job  role     city      seen                 closed  technologies
    A    Backend  Tel Aviv  Nov 10, first look   -       Python, Kafka
    B    Backend  Tel Aviv  Nov 14               -       Python
    C    Sales    (none)    Nov 11               Nov 15  -
    D    Backend  Haifa     Nov 12               Nov 13  Go
    E    Sales    (none)    Nov 10, first look   -       -
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from jobmarket.api import create_app
from jobmarket.db.models import (
    CleanCompany,
    CleanTechnology,
    EtlState,
    IngestionRun,
    Job,
    JobTechnology,
    Location,
)


def utc(day: int) -> datetime:
    return datetime(2026, 11, day, 12, tzinfo=UTC)


@pytest.fixture
def empty_client(session_factory):
    with TestClient(create_app(session_factory)) as c:
        yield c


@pytest.fixture
def client(session_factory, empty_client):
    with session_factory.begin() as session:
        session.add(IngestionRun(started_at=utc(10), status="success", environment="test"))
        last = IngestionRun(started_at=utc(16), status="success", environment="test")
        company = CleanCompany(source="greenhouse", company_key="acme", name="Acme")
        tel_aviv = Location(city="Tel Aviv-Yafo", region="Center")
        haifa = Location(city="Haifa", region="North")
        techs = {
            n: CleanTechnology(name=n, category="Languages") for n in ("Python", "Kafka", "Go")
        }
        session.add_all([last, company, tel_aviv, haifa, *techs.values()])
        session.flush()
        session.add(EtlState(id=1, last_run_id=last.run_id, rules_fingerprint="x"))

        def job(key, role, is_tech, city, first_seen, closed=None, first_run=False, tech=()):
            j = Job(
                company_id=company.company_id,
                external_id=key,
                title=f"{role} {key}",
                role_category=role,
                is_tech=is_tech,
                seniority="Not specified",
                employment_type="Full-time",
                location_id=city.location_id if city else None,
                first_seen_at=first_seen,
                last_seen_at=closed - timedelta(hours=12) if closed else utc(16),
                closed_at=closed,
                is_active=closed is None,
                seen_in_first_run=first_run,
                content_hash="x" * 64,
                content_updated_at=first_seen,
            )
            session.add(j)
            session.flush()
            for name in tech:
                session.add(JobTechnology(job_id=j.job_id, technology_id=techs[name].technology_id))

        job("A", "Backend", True, tel_aviv, utc(10), first_run=True, tech=("Python", "Kafka"))
        job("B", "Backend", True, tel_aviv, utc(14), tech=("Python",))
        job("C", "Sales & Customer Success", False, None, utc(11), closed=utc(15))
        job("D", "Backend", True, haifa, utc(12), closed=utc(13), tech=("Go",))
        job("E", "Sales & Customer Success", False, None, utc(10), first_run=True)
    return empty_client


def get(client, url: str):
    response = client.get(url)
    assert response.status_code == 200, response.json()
    return response.json()


def test_overview(client):
    assert get(client, "/analytics/overview") == {
        "as_of_date": "2026-11-16",
        "data_since": "2026-11-10",
        "open_jobs": 3,
        "open_tech_jobs": 2,
        "hiring_companies": 1,
        "opened_last_7_days": 3,
        "closed_last_7_days": 2,
    }


def test_overview_before_any_data(empty_client):
    response = empty_client.get("/analytics/overview")
    assert response.status_code == 404
    assert response.json()["error"]["message"].startswith("no data yet")


def test_roles_biggest_first(client):
    assert get(client, "/analytics/roles") == [
        {"role_category": "Backend", "is_tech": True, "open_jobs": 2, "pct_of_open_jobs": 66.7},
        {
            "role_category": "Sales & Customer Success",
            "is_tech": False,
            "open_jobs": 1,
            "pct_of_open_jobs": 33.3,
        },
    ]


def test_technologies_overall(client):
    body = get(client, "/analytics/technologies")
    assert body["role"] is None
    assert body["base_jobs"] == 3
    assert [(t["rank"], t["technology"], t["open_jobs"], t["pct"]) for t in body["items"]] == [
        (1, "Python", 2, 66.7),
        (2, "Kafka", 1, 33.3),  # not Go: its only job (D) is closed
    ]
    assert [t["technology"] for t in get(client, "/analytics/technologies?limit=1")["items"]] == [
        "Python"
    ]


def test_technologies_within_a_role(client):
    body = get(client, "/analytics/technologies?role=backend")
    assert body["role"] == "Backend"
    assert body["base_jobs"] == 2  # A and B
    assert [(t["rank"], t["technology"], t["pct"]) for t in body["items"]] == [
        (1, "Python", 100.0),
        (2, "Kafka", 50.0),
    ]


def test_technologies_unknown_role(client):
    response = client.get("/analytics/technologies?role=backnd")
    assert response.status_code == 422
    assert "Did you mean 'Backend'?" in response.json()["error"]["message"]


def test_locations(client):
    body = get(client, "/analytics/locations")
    assert [(c["city"], c["open_jobs"]) for c in body] == [
        ("Tel Aviv-Yafo", 2),
        ("Unknown city", 1),
    ]


def test_trends_by_day(client):
    body = get(client, "/analytics/trends")
    assert [(p["period_start"], p["opened"], p["closed"], p["open_at_end"]) for p in body] == [
        ("2026-11-10", 0, 0, 2),
        ("2026-11-11", 1, 0, 3),
        ("2026-11-12", 1, 0, 4),
        ("2026-11-13", 0, 1, 3),
        ("2026-11-14", 1, 0, 4),
        ("2026-11-15", 0, 1, 3),
        ("2026-11-16", 0, 0, 3),
    ]


def test_trends_by_week_and_month(client):
    # The Israeli week starts on Sunday: Nov 8 and Nov 15.
    assert get(client, "/analytics/trends?period=week") == [
        {
            "period_start": "2026-11-08",
            "days_with_data": 5,
            "opened": 3,
            "closed": 1,
            "open_at_end": 4,
        },
        {
            "period_start": "2026-11-15",
            "days_with_data": 2,
            "opened": 0,
            "closed": 1,
            "open_at_end": 3,
        },
    ]
    assert get(client, "/analytics/trends?period=month") == [
        {
            "period_start": "2026-11-01",
            "days_with_data": 7,
            "opened": 3,
            "closed": 2,
            "open_at_end": 3,
        },
    ]


def test_trends_unknown_period(client):
    response = client.get("/analytics/trends?period=year")
    assert response.status_code == 422


def test_time_open(client):
    assert get(client, "/analytics/time-open") == {
        "overall": {"closed_jobs": 2, "avg_days_open": 2.5, "median_days_open": 2.5},
        "by_role": [
            {
                "role_category": "Backend",
                "closed_jobs": 1,
                "avg_days_open": 1.0,
                "median_days_open": 1.0,
            },
            {
                "role_category": "Sales & Customer Success",
                "closed_jobs": 1,
                "avg_days_open": 4.0,
                "median_days_open": 4.0,
            },
        ],
    }


def test_time_open_with_nothing_closed_yet(empty_client):
    body = get(empty_client, "/analytics/time-open")
    assert body == {
        "overall": {"closed_jobs": 0, "avg_days_open": None, "median_days_open": None},
        "by_role": [],
    }
