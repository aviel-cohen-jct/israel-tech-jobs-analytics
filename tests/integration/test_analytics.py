"""The analytics views (SRS phase 5), on small hand-made data whose right answer is known.

A wrong view raises no error: it just returns a wrong number. These tests are what catch it.
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text

from jobmarket.db.models import (
    CleanCompany,
    CleanTechnology,
    EtlState,
    IngestionRun,
    Job,
    JobTechnology,
    Location,
)


def utc(day: int, hour: int = 12, minute: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute, tzinfo=UTC)


def rows(session_factory, sql: str, **params) -> list:
    with session_factory() as session:
        return list(session.execute(text(sql), params))


# ------------------------------------------------------------------ fact_jobs, one job at a time


@pytest.fixture
def add_job(session_factory):
    """Adds one clean job; returns its job_id."""
    with session_factory.begin() as session:
        company = CleanCompany(source="greenhouse", company_key="acme", name="Acme")
        session.add(company)
        session.flush()
        company_id = company.company_id

    def add(external_id: str, *, first_seen, last_seen, closed=None, first_run=False) -> int:
        with session_factory.begin() as session:
            job = Job(
                company_id=company_id,
                external_id=external_id,
                title="Backend Engineer",
                role_category="Backend",
                is_tech=True,
                seniority="Not specified",
                employment_type="Full-time",
                first_seen_at=first_seen,
                last_seen_at=last_seen,
                closed_at=closed,
                is_active=closed is None,
                seen_in_first_run=first_run,
                content_hash="x" * 64,
                content_updated_at=first_seen,
            )
            session.add(job)
            session.flush()
            return job.job_id

    return add


def fact(session_factory, job_id: int):
    (row,) = rows(
        session_factory, "SELECT * FROM analytics.fact_jobs WHERE job_id = :id", id=job_id
    )
    return row


def test_closed_job_we_saw_open_has_an_exact_duration(session_factory, add_job):
    job_id = add_job("1", first_seen=utc(10), last_seen=utc(14), closed=utc(15))
    row = fact(session_factory, job_id)

    assert row.days_open == 5  # from the day it appeared to the day it disappeared
    assert row.days_open_exact
    assert row.closed_date == date(2026, 11, 15)
    assert not row.is_active


def test_job_from_the_first_look_is_only_a_minimum(session_factory, add_job):
    job_id = add_job("1", first_seen=utc(10), last_seen=utc(16), first_run=True)
    row = fact(session_factory, job_id)

    assert row.days_open == 6  # at least 6: it existed before we started watching
    assert not row.days_open_exact
    assert row.closed_date is None
    assert row.is_active


def test_open_job_counts_until_the_last_run_that_saw_it(session_factory, add_job):
    """Not until "now": if collection stops, the numbers must not keep growing."""
    job_id = add_job("1", first_seen=utc(10), last_seen=utc(12))
    assert fact(session_factory, job_id).days_open == 2


def test_dates_are_in_israel_time(session_factory, add_job):
    # 23:30 UTC on Nov 10 is already 01:30 on Nov 11 in Israel (UTC+2 in November).
    job_id = add_job("1", first_seen=utc(10, 23, 30), last_seen=utc(11, 23, 30))
    row = fact(session_factory, job_id)

    assert row.first_seen_date == date(2026, 11, 11)
    assert row.days_open == 1


# ------------------------------------------------------------------ the reports, on a small world
#
# Runs on Nov 10 (our first) and Nov 16 (the last one processed: "today").
#
#   job  role     city      seen                 closed  technologies
#   A    Backend  Tel Aviv  Nov 10, first look   -       Python, Kafka
#   B    Backend  Tel Aviv  Nov 14               -       Python
#   C    Sales    (none)    Nov 11               Nov 15  -
#   D    Backend  Haifa     Nov 12               Nov 13  Go
#   E    Sales    (none)    Nov 10, first look   -       -
#
# Open now: A, B, E.


@pytest.fixture
def world(session_factory):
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
        job("C", "Sales", False, None, utc(11), closed=utc(15))
        job("D", "Backend", True, haifa, utc(12), closed=utc(13), tech=("Go",))
        job("E", "Sales", False, None, utc(10), first_run=True)


def test_data_freshness_and_dates(session_factory, world):
    (fresh,) = rows(session_factory, "SELECT * FROM analytics.data_freshness")
    assert fresh.as_of_date == date(2026, 11, 16)
    assert fresh.data_since == date(2026, 11, 10)

    days = rows(session_factory, "SELECT * FROM analytics.dim_date ORDER BY date")
    assert [d.date for d in days] == [date(2026, 11, n) for n in range(10, 17)]
    for d in days:
        assert d.is_weekend == (d.date.weekday() in (4, 5))  # Friday, Saturday
        assert d.week_start.weekday() == 6  # the Israeli week starts on Sunday
        assert d.week_start <= d.date < d.week_start + timedelta(days=7)


def test_last_7_days_flags(session_factory, world):
    """The rule for "opened" and "closed" this week, on every job. "Today" is Nov 16."""
    result = {
        r.title[-1]: (r.opened_last_7_days, r.closed_last_7_days)
        for r in rows(session_factory, "SELECT * FROM analytics.fact_jobs")
    }
    assert result == {
        "A": (False, False),  # already there on our first look: we did not see it open
        "B": (True, False),
        "C": (True, True),
        "D": (True, True),
        "E": (False, False),
    }


def test_last_7_days_flags_before_the_first_transform(session_factory, add_job):
    """No "today" yet: the jobs are still there, and the flags are false, not empty."""
    job_id = add_job("1", first_seen=utc(10), last_seen=utc(14), closed=utc(15))
    row = fact(session_factory, job_id)
    assert row.opened_last_7_days is False
    assert row.closed_last_7_days is False


def test_kpi_overview(session_factory, world):
    (kpi,) = rows(session_factory, "SELECT * FROM analytics.kpi_overview")
    assert kpi.open_jobs == 3  # A, B, E
    assert kpi.open_tech_jobs == 2  # A, B
    assert kpi.hiring_companies == 1
    assert kpi.opened_last_7_days == 3  # B, C, D - not A and E: they were already there
    assert kpi.closed_last_7_days == 2  # C, D


def test_jobs_by_role(session_factory, world):
    result = {
        r.role_category: r for r in rows(session_factory, "SELECT * FROM analytics.jobs_by_role")
    }
    assert result["Backend"].open_jobs == 2
    assert float(result["Backend"].pct_of_open_jobs) == 66.7
    assert result["Backend"].is_tech
    assert result["Sales"].open_jobs == 1
    assert float(result["Sales"].pct_of_open_jobs) == 33.3


def test_jobs_by_city_keeps_unknown_cities(session_factory, world):
    result = {
        r.city: r.open_jobs for r in rows(session_factory, "SELECT * FROM analytics.jobs_by_city")
    }
    assert result == {"Tel Aviv-Yafo": 2, "Unknown city": 1}  # Haifa's only job (D) is closed


def test_top_technologies_counts_open_jobs_only(session_factory, world):
    result = {
        r.technology: (r.open_jobs, float(r.pct_of_open_jobs))
        for r in rows(session_factory, "SELECT * FROM analytics.top_technologies")
    }
    assert result == {"Python": (2, 66.7), "Kafka": (1, 33.3)}  # not Go: D is closed


def test_technologies_by_role_are_ranked(session_factory, world):
    result = rows(
        session_factory,
        "SELECT * FROM analytics.technologies_by_role WHERE role_category = 'Backend' "
        "ORDER BY rank_in_role",
    )
    assert [
        (r.technology, r.open_jobs, float(r.pct_of_role_jobs), r.rank_in_role) for r in result
    ] == [
        ("Python", 2, 100.0, 1),  # both open Backend jobs
        ("Kafka", 1, 50.0, 2),
    ]


def test_daily_trend(session_factory, world):
    result = rows(session_factory, "SELECT * FROM analytics.daily_trend ORDER BY date")
    assert [(r.date.day, r.open_jobs, r.opened, r.closed) for r in result] == [
        (10, 2, 0, 0),  # A, E were already there: open, but not "opened"
        (11, 3, 1, 0),  # + C
        (12, 4, 1, 0),  # + D
        (13, 3, 0, 1),  # - D
        (14, 4, 1, 0),  # + B
        (15, 3, 0, 1),  # - C
        (16, 3, 0, 0),
    ]


def test_days_open_by_role_uses_exact_durations_only(session_factory, world):
    result = {
        r.role_category: (r.closed_jobs, float(r.avg_days_open), r.median_days_open)
        for r in rows(session_factory, "SELECT * FROM analytics.days_open_by_role")
    }
    assert result == {"Backend": (1, 1.0, 1), "Sales": (1, 4.0, 4)}  # D: 12->13, C: 11->15


# ------------------------------------------------------------------ hybrid work, per company
#
# Real sentences from the postings (2026-11-26). One company per case. Only wordings about
# the workplace count (an allow list): a new technical use of the word must not count.


@pytest.mark.parametrize(
    ("descriptions", "expected"),
    [
        # Every workplace wording we saw:
        (["Glilot\nHybrid\nFull-time\nWhat you'll do:"], True),
        (["Role summary -\nHybrid\nFull-time"], True),
        (["Location: Givatayim (Tel Aviv area), Israel. Hybrid.\nHow to apply"], True),
        (["Experience: 5+ Years Work model: Hybrid\nWe Are"], True),
        (["*All Similarweb offices work in a hybrid model, so you can work from home"], True),
        (["candidates will follow our hybrid work model. This includes"], True),
        (["We follow a hybrid working model that combines working from home"], True),
        (["We offer a hybrid work schedule with 3 days in-office"], True),
        (["flexible, and hybrid work environment.\n#IL-Hybrid"], True),
        (["Health insurance\nHybrid work and a lovely office in TLV"], True),
        (["Hybrid work:\nAt Forter, we embrace a hybrid work model"], True),
        (["Hybrid position, Monday–Friday\nAt JFrog, we're reinventing DevOps"], True),
        (["Hybrid position based in our Netanya office."], True),
        (["Hybrid student role in Haifa (2 days in office + remote)."], True),
        (["We're a hybrid company with a big vision and a startup soul."], True),
        (["Our Tel-Aviv team is working in a hybrid of remote and in-office work."], True),
        (["- Proven experience in global B2C companies.\n#LI-TL1 #LI-Hybrid"], True),
        (["Industry certifications such as OSCP.\n#LI-HYBRID\n#LI-AZ1"], True),
        (["- Experience writing operational SOPs.\n#LI-Hybrid"], True),
        # The word, but about technology or business, not the workplace:
        (["Demonstrated experience managing hybrid-cloud infrastructure (must)."], False),
        (["Experience with hybrid cloud environments."], False),
        (["state-of-the-art indexing, vector/hybrid retrieval, and serving"], False),
        (["Experience building hybrid search over text and vectors."], False),
        (["Lead the evolution of our hybrid and usage-based pricing models"], False),
        (["Hands-on experience with usage-based or hybrid pricing models."], False),
        (["reliable delivery of our SaaS and hybrid offerings. This role"], False),
        (["- Support hybrid and multi-cloud patterns that align with customers"], False),
        (["Build a hybrid model that combines rules and machine learning."], False),
        (["Run hybrid workloads on Kubernetes."], False),
        # One real mention is enough, even next to a technical one:
        (["Experience with hybrid cloud.", "This is a hybrid position."], True),
        ([None, "No word about it here."], False),
    ],
)
def test_mentions_hybrid(session_factory, descriptions, expected):
    company_id = add_company_with_jobs(session_factory, descriptions)
    assert mentions_hybrid(session_factory, company_id) is expected


def test_mentions_hybrid_counts_open_jobs_only(session_factory):
    company_id = add_company_with_jobs(session_factory, ["Hybrid position"], closed=True)
    assert mentions_hybrid(session_factory, company_id) is False


def add_company_with_jobs(session_factory, descriptions, closed=False) -> int:
    with session_factory.begin() as session:
        company = CleanCompany(source="greenhouse", company_key="acme", name="Acme")
        session.add(company)
        session.flush()
        for i, description in enumerate(descriptions):
            session.add(
                Job(
                    company_id=company.company_id,
                    external_id=str(i),
                    title="Backend Engineer",
                    role_category="Backend",
                    is_tech=True,
                    seniority="Not specified",
                    employment_type="Full-time",
                    description_text=description,
                    first_seen_at=utc(10),
                    last_seen_at=utc(14),
                    closed_at=utc(15) if closed else None,
                    is_active=not closed,
                    seen_in_first_run=False,
                    content_hash="x" * 64,
                    content_updated_at=utc(10),
                )
            )
        return company.company_id


def mentions_hybrid(session_factory, company_id: int) -> bool:
    (row,) = rows(
        session_factory,
        "SELECT mentions_hybrid FROM analytics.dim_company WHERE company_id = :id",
        id=company_id,
    )
    return row.mentions_hybrid


def test_no_data_yet(session_factory):
    """Before the first transform there is no "today": the reports are empty, not an error."""
    assert rows(session_factory, "SELECT * FROM analytics.kpi_overview") == []
    assert rows(session_factory, "SELECT * FROM analytics.daily_trend") == []
