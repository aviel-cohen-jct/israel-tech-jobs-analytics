"""/jobs and /jobs/{job_id}, on a small world whose answers are known.

    title   company  role              city      status  first seen  technologies
    A       Acme     Backend           Tel Aviv  open    Nov 16      Python, Kubernetes
    B       Acme     Sales             Haifa     open    Nov 15      -
    C       Globex   Backend           (none)    closed  Nov 12      Python
    D       Globex   Data Engineering  Tel Aviv  open    Nov 14      Python

Newest first, so the open jobs come back as A, B, D.
"""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from jobmarket.api import create_app
from jobmarket.db.models import CleanCompany, CleanTechnology, Job, JobTechnology, Location


def utc(day: int) -> datetime:
    return datetime(2026, 11, day, 12, tzinfo=UTC)


@pytest.fixture
def client(session_factory):
    with session_factory.begin() as session:
        acme = CleanCompany(source="greenhouse", company_key="acme", name="Acme")
        globex = CleanCompany(source="lever", company_key="globex", name="Globex")
        tel_aviv = Location(city="Tel Aviv-Yafo", region="Center")
        haifa = Location(city="Haifa", region="North")
        python = CleanTechnology(name="Python", category="Languages")
        k8s = CleanTechnology(name="Kubernetes", category="DevOps & Infrastructure")
        session.add_all([acme, globex, tel_aviv, haifa, python, k8s])
        session.flush()

        def job(title, company, role, is_tech, city, day, closed=None, tech=()):
            j = Job(
                company_id=company.company_id,
                external_id=title,
                title=title,
                role_category=role,
                is_tech=is_tech,
                seniority="Senior",
                employment_type="Full-time",
                location_id=city.location_id if city else None,
                location_raw=city.city if city else "Israel",
                description_text=f"About job {title}",
                url=f"https://example.com/{title}",
                first_seen_at=utc(day),
                last_seen_at=utc(17),
                closed_at=closed,
                is_active=closed is None,
                seen_in_first_run=False,
                content_hash="x" * 64,
                content_updated_at=utc(day),
            )
            session.add(j)
            session.flush()
            for t in tech:
                session.add(JobTechnology(job_id=j.job_id, technology_id=t.technology_id))

        job("A", acme, "Backend", True, tel_aviv, 16, tech=(python, k8s))
        job("B", acme, "Sales & Customer Success", False, haifa, 15)
        job("C", globex, "Backend", True, None, 12, closed=utc(13), tech=(python,))
        job("D", globex, "Data Engineering", True, tel_aviv, 14, tech=(python,))

    with TestClient(create_app(session_factory)) as c:
        yield c


def titles(client, url: str) -> list[str]:
    response = client.get(url)
    assert response.status_code == 200, response.json()
    return [j["title"] for j in response.json()["items"]]


def job_id(client, title: str) -> int:
    items = client.get("/jobs?status=all").json()["items"]
    return next(j["job_id"] for j in items if j["title"] == title)


# ------------------------------------------------------------------ /jobs


def test_open_jobs_newest_first_by_default(client):
    body = client.get("/jobs").json()
    assert body["total"] == 3
    assert [j["title"] for j in body["items"]] == ["A", "B", "D"]


def test_status(client):
    assert titles(client, "/jobs?status=closed") == ["C"]
    assert titles(client, "/jobs?status=all") == ["A", "B", "D", "C"]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("role=backend", ["A"]),  # C is Backend too, but closed
        ("city=tlv", ["A", "D"]),  # an English spelling of Tel Aviv-Yafo
        ("city=Haifa", ["B"]),
        ("technology=k8s", ["A"]),
        ("technology=python&status=all", ["A", "D", "C"]),
        ("company=GLOBEX", ["D"]),
        ("is_tech=false", ["B"]),
        ("since=2026-11-15", ["A", "B"]),
        ("role=Backend&city=Tel Aviv&technology=Python", ["A"]),  # filters combine
        ("city=Haifa&technology=Python", []),  # valid values, no such job: empty, not an error
    ],
)
def test_filters(client, query, expected):
    assert titles(client, f"/jobs?{query}") == expected


def test_city_unknown_job_keeps_null_city(client):
    (job,) = client.get("/jobs?status=closed").json()["items"]
    assert job["city"] is None and job["region"] is None


def test_pages(client):
    first = client.get("/jobs?limit=2").json()
    assert (first["total"], [j["title"] for j in first["items"]]) == (3, ["A", "B"])
    second = client.get("/jobs?limit=2&offset=2").json()
    assert (second["total"], [j["title"] for j in second["items"]]) == (3, ["D"])
    beyond = client.get("/jobs?offset=50").json()
    assert (beyond["total"], beyond["items"]) == (3, [])


def test_unknown_value_is_a_helpful_error(client):
    response = client.get("/jobs?company=Globx")
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["message"] == "unknown company: 'Globx'. Did you mean 'Globex'?"
    assert error["details"]["valid_values"] == ["Acme", "Globex"]


@pytest.mark.parametrize(
    "query", ["limit=0", "limit=101", "offset=-1", "status=maybe", "since=yesterday"]
)
def test_invalid_parameters(client, query):
    response = client.get(f"/jobs?{query}")
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "invalid request parameters"


# ------------------------------------------------------------------ /jobs/{job_id}


def test_one_job_in_full(client):
    body = client.get(f"/jobs/{job_id(client, 'A')}").json()
    assert body["title"] == "A"
    assert body["company"] == "Acme"
    assert body["source"] == "greenhouse"
    assert body["city"] == "Tel Aviv-Yafo"
    assert body["technologies"] == ["Kubernetes", "Python"]
    assert body["description"] == "About job A"
    assert body["url"] == "https://example.com/A"


def test_job_not_found(client):
    response = client.get("/jobs/999999")
    assert response.status_code == 404
    assert response.json()["error"]["message"] == "job not found: 999999"


def test_job_id_must_be_a_number(client):
    response = client.get("/jobs/abc")
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["parameter"] == "job_id"
