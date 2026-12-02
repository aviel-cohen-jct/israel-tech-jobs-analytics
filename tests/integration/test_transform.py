"""ETL (raw -> clean) tests against a real PostgreSQL.

Raw data is produced by the real Collector with a fake connector, exactly like production,
then the Transformer is run and the clean layer is checked.
"""

import pytest
from sqlalchemy import func, select

from jobmarket.companies import Company
from jobmarket.connectors.base import FetchError
from jobmarket.db.models import (
    CleanCompany,
    CleanTechnology,
    EtlState,
    IngestionRun,
    Job,
    JobTechnology,
    Location,
)
from jobmarket.ingestion import Collector
from jobmarket.processing.locations import City
from jobmarket.processing.roles import load_roles
from jobmarket.processing.technologies import load_technologies
from jobmarket.transform import Transformer

pytestmark = pytest.mark.integration

CITIES = [
    City(city="Tel Aviv-Yafo", region="Center", aliases=["Tel Aviv"]),
    City(city="Herzliya", region="Sharon"),
]


def company(key: str) -> Company:
    return Company(name=key.title(), ats="greenhouse", board_token=key)


def job(id_: int, title: str = "Backend Engineer", location: str = "Tel Aviv") -> dict:
    return {
        "id": id_,
        "title": title,
        "location": {"name": location},
        "content": "&lt;p&gt;We use &lt;b&gt;Python&lt;/b&gt;&lt;/p&gt;",
        "absolute_url": f"https://example.com/jobs/{id_}",
        "first_published": "2026-11-01T10:00:00+02:00",
        "departments": [{"name": "R&D "}],
    }


@pytest.fixture
def collector(session_factory, fake):
    return Collector(session_factory, {"greenhouse": fake}, request_delay_seconds=0)


@pytest.fixture
def transformer(session_factory):
    return Transformer(
        session_factory,
        cities=CITIES,
        roles=load_roles(),  # the real config/roles.yaml
        technologies=load_technologies(),  # the real config/technologies.yaml
        company_names={("greenhouse", "acme"): "Acme Ltd"},
    )


def jobs_by_id(session_factory) -> dict[str, Job]:
    with session_factory() as s:
        return {j.external_id: j for j in s.scalars(select(Job))}


def run_times(session_factory) -> list:
    with session_factory() as s:
        return list(s.scalars(select(IngestionRun.started_at).order_by(IngestionRun.run_id)))


def test_new_israeli_jobs_are_inserted_and_others_ignored(
    collector, fake, transformer, session_factory
):
    fake.jobs["acme"] = [job(1), job(2, location="Herzliya, Israel"), job(3, location="London")]
    collector.run([company("acme")])

    counts = transformer.run()

    assert counts.inserted == 2
    jobs = jobs_by_id(session_factory)
    assert set(jobs) == {"1", "2"}  # London is not in clean (D-15)
    j = jobs["1"]
    (t,) = run_times(session_factory)
    assert j.title == "Backend Engineer"
    assert j.department == "R&D"
    assert j.description_text == "We use Python"
    assert j.url == "https://example.com/jobs/1"
    assert j.published_at.isoformat() == "2026-11-01T08:00:00+00:00"
    assert j.first_seen_at == j.last_seen_at == j.content_updated_at == t  # time of the RUN
    assert j.is_active and j.closed_at is None
    assert j.seen_in_first_run  # existed in the company's first fetch (D-05)
    assert (j.role_category, j.is_tech, j.seniority, j.employment_type) == (
        "Backend", True, "Not specified", "Full-time"
    )
    with session_factory() as s:
        assert s.scalar(select(CleanCompany.name)) == "Acme Ltd"
        city = s.scalar(select(Location.city).where(Location.location_id == jobs["2"].location_id))
        assert city == "Herzliya"


def test_job_seen_again_updates_only_last_seen(collector, fake, transformer, session_factory):
    fake.jobs["acme"] = [job(1)]
    collector.run([company("acme")])
    collector.run([company("acme")])

    transformer.run()

    t1, t2 = run_times(session_factory)
    j = jobs_by_id(session_factory)["1"]
    assert j.first_seen_at == t1
    assert j.last_seen_at == t2
    assert j.content_updated_at == t1  # content did not change


def test_changed_job_is_updated(collector, fake, transformer, session_factory):
    fake.jobs["acme"] = [job(1)]
    collector.run([company("acme")])
    fake.jobs["acme"] = [job(1, title="Senior Backend Engineer")]
    collector.run([company("acme")])

    counts = transformer.run()

    assert (counts.inserted, counts.updated) == (1, 1)
    t1, t2 = run_times(session_factory)
    j = jobs_by_id(session_factory)["1"]
    assert j.title == "Senior Backend Engineer"
    assert j.seniority == "Senior"  # reclassified with the new title
    assert j.first_seen_at == t1
    assert j.content_updated_at == t2


def test_missing_job_is_closed_and_reopened_when_it_returns(
    collector, fake, transformer, session_factory
):
    fake.jobs["acme"] = [job(1), job(2)]
    collector.run([company("acme")])
    fake.jobs["acme"] = [job(1)]  # job 2 disappeared
    collector.run([company("acme")])
    transformer.run()

    t1, t2 = run_times(session_factory)
    j2 = jobs_by_id(session_factory)["2"]
    assert not j2.is_active
    assert j2.closed_at == t2
    assert j2.last_seen_at == t1

    fake.jobs["acme"] = [job(1), job(2)]  # job 2 is back
    collector.run([company("acme")])
    counts = transformer.run()

    assert counts.reopened == 1
    j2 = jobs_by_id(session_factory)["2"]
    assert j2.is_active and j2.closed_at is None


def test_failed_fetch_never_closes_jobs(collector, fake, transformer, session_factory):
    """D-04: a company whose fetch failed is skipped; its jobs stay open."""
    fake.jobs["acme"] = [job(1), job(2)]
    collector.run([company("acme")])
    fake.jobs["acme"] = FetchError("HTTP 503", http_status=503)
    collector.run([company("acme")])

    counts = transformer.run()

    assert counts.closed == 0
    t1, _ = run_times(session_factory)
    for j in jobs_by_id(session_factory).values():
        assert j.is_active
        assert j.last_seen_at == t1  # not seen in the failed run, but not closed either


def test_posting_without_a_title_is_rejected_but_the_job_stays_open(
    collector, fake, transformer, session_factory
):
    """A broken posting is not a closed job: the source still lists it."""
    fake.jobs["acme"] = [job(1)]
    collector.run([company("acme")])
    fake.jobs["acme"] = [job(1, title="  "), job(2, title="")]  # 1 lost its title; 2 never had one
    collector.run([company("acme")])

    counts = transformer.run()

    assert counts.rejected == 2
    _, t2 = run_times(session_factory)
    jobs = jobs_by_id(session_factory)
    assert set(jobs) == {"1"}  # job 2 is not inserted
    assert jobs["1"].is_active
    assert jobs["1"].last_seen_at == t2  # still seen in the source
    assert jobs["1"].title == "Backend Engineer"  # the last good version is kept


def test_jobs_of_a_company_added_later_are_not_first_run(
    collector, fake, transformer, session_factory
):
    """D-05 is per company: a company's first fetch has unknown real opening dates."""
    fake.jobs["acme"] = [job(1)]
    collector.run([company("acme")])
    fake.jobs["acme"] = [job(1), job(2)]  # job 2 opened after we started watching acme
    fake.jobs["newco"] = [job(10)]  # newco added to companies.yaml now
    collector.run([company("acme"), company("newco")])

    transformer.run()

    jobs = jobs_by_id(session_factory)
    assert jobs["1"].seen_in_first_run
    assert not jobs["2"].seen_in_first_run
    assert jobs["10"].seen_in_first_run


def test_job_moved_out_of_israel_is_removed(collector, fake, transformer, session_factory):
    fake.jobs["acme"] = [job(1)]
    collector.run([company("acme")])
    fake.jobs["acme"] = [job(1, location="Berlin")]
    collector.run([company("acme")])

    counts = transformer.run()

    assert counts.removed == 1
    assert jobs_by_id(session_factory) == {}


def test_only_new_runs_are_processed(collector, fake, transformer, session_factory):
    fake.jobs["acme"] = [job(1)]
    collector.run([company("acme")])
    assert transformer.run().runs == 1
    assert transformer.run().runs == 0  # nothing new

    collector.run([company("acme")])
    assert transformer.run().runs == 1
    with session_factory() as s:
        assert s.get_one(EtlState, 1).last_run_id == 2


def snapshot(session_factory) -> list[tuple]:
    """All clean.jobs content, without the surrogate key."""
    with session_factory() as s:
        rows = s.scalars(select(Job).order_by(Job.company_id, Job.external_id))
        return [
            tuple(getattr(j, c.key) for c in Job.__table__.columns if c.key != "job_id")
            for j in rows
        ]


def test_rebuild_gives_the_same_result_as_daily_processing(
    collector, fake, transformer, session_factory
):
    """D-14: processing run by run, as in production, equals a full rebuild from raw."""
    scenario = [
        {"acme": [job(1), job(2), job(3, location="London")], "beta": [job(20)]},
        {"acme": [job(1, title="Staff Engineer"), job(3, location="London")], "beta": [job(20)]},
        {"acme": [job(1, title="Staff Engineer"), job(2)], "beta": FetchError("down")},
        {"acme": [job(2), job(4, location="Herzliya")], "beta": [job(21)]},
    ]
    for day in scenario:
        fake.jobs.update(day)
        collector.run([company("acme"), company("beta")])
        transformer.run()  # daily, after every collection
    daily = snapshot(session_factory)

    transformer.run(rebuild=True)
    rebuilt = snapshot(session_factory)

    assert len(daily) == 5  # acme 1, 2, 4 and beta 20, 21 (job 3 is in London)
    assert rebuilt == daily


def test_rule_change_triggers_automatic_rebuild(collector, fake, session_factory):
    """Changing roles.yaml / locations.yaml reclassifies all history on the next transform."""
    fake.jobs["acme"] = [job(1, title="Prompt Wrangler")]
    collector.run([company("acme")])
    collector.run([company("acme")])
    roles = load_roles()
    before = Transformer(
        session_factory, cities=CITIES, roles=roles, technologies=load_technologies()
    )
    before.run()
    assert jobs_by_id(session_factory)["1"].role_category == "Other"

    # Someone adds "wrangler" to the AI rule in roles.yaml.
    ai_rule = next(r for r in roles.role_categories.rules if r.name == "Data Science & AI")
    ai_rule.keywords.append("wrangler")
    after = Transformer(
        session_factory, cities=CITIES, roles=roles, technologies=load_technologies()
    )
    assert after.rules_fingerprint != before.rules_fingerprint

    counts = after.run()  # no new collection run, but the rules changed

    assert counts.runs == 2  # all runs were replayed
    assert jobs_by_id(session_factory)["1"].role_category == "Data Science & AI"
    with session_factory() as s:
        assert s.get_one(EtlState, 1).rules_fingerprint == after.rules_fingerprint
    assert after.run().runs == 0  # and the next transform is back to normal


def job_techs(session_factory) -> dict[str, set[str]]:
    """external_id -> names of the technologies linked to that job."""
    with session_factory() as s:
        rows = s.execute(
            select(Job.external_id, CleanTechnology.name)
            .join(JobTechnology, JobTechnology.job_id == Job.job_id)
            .join(CleanTechnology, CleanTechnology.technology_id == JobTechnology.technology_id)
        )
        result: dict[str, set[str]] = {}
        for ext_id, name in rows:
            result.setdefault(ext_id, set()).add(name)
        return result


def with_text(id_: int, text: str, **kwargs) -> dict:
    return job(id_, **kwargs) | {"content": f"&lt;p&gt;{text}&lt;/p&gt;"}


def test_technologies_are_linked_and_replaced_when_content_changes(
    collector, fake, transformer, session_factory
):
    fake.jobs["acme"] = [
        with_text(1, "We use Python, Kafka and AWS"),
        with_text(2, "Excellent communication skills"),
    ]
    collector.run([company("acme")])
    transformer.run()
    assert job_techs(session_factory) == {"1": {"Python", "Kafka", "AWS"}}

    fake.jobs["acme"] = [with_text(1, "We moved to Go and GCP"), with_text(2, "Excel (must)")]
    collector.run([company("acme")])
    counts = transformer.run()

    assert job_techs(session_factory) == {"1": {"Go", "GCP"}, "2": {"Excel"}}
    assert counts.technology_links == 3
    with session_factory() as s:
        category = s.scalar(select(CleanTechnology.category).where(CleanTechnology.name == "GCP"))
        assert category == "Cloud"


def test_technologies_in_the_title_count(collector, fake, transformer, session_factory):
    fake.jobs["acme"] = [with_text(1, "Join us", title="Senior Backend Engineer (Python)")]
    collector.run([company("acme")])
    transformer.run()
    assert job_techs(session_factory) == {"1": {"Python"}}


def test_links_are_removed_with_the_job(collector, fake, transformer, session_factory):
    fake.jobs["acme"] = [with_text(1, "Python")]
    collector.run([company("acme")])
    fake.jobs["acme"] = [with_text(1, "Python", location="Berlin")]  # moved out of Israel
    collector.run([company("acme")])
    transformer.run()

    assert job_techs(session_factory) == {}
    with session_factory() as s:
        assert s.scalar(select(func.count()).select_from(JobTechnology)) == 0


def test_jobs_from_two_sources_live_side_by_side(session_factory, transformer):
    """A Greenhouse company and an Ashby company in the same run; each gets its own parser."""
    from jobmarket.connectors.base import Connector, FetchResult

    class FakeAshby(Connector):
        source = "ashby"

        def fetch_jobs(self, company):
            return FetchResult(
                http_status=200,
                jobs=[
                    {
                        "id": "a-1",
                        "title": "Senior Data Engineer",
                        "location": "TLV",
                        "address": {"postalAddress": {"addressCountry": "Israel"}},
                        "descriptionPlain": "We use Spark and Snowflake",
                        "jobUrl": "https://jobs.ashbyhq.com/acme/a-1",
                        "isListed": True,
                    }
                ],
            )

        def external_id(self, job):
            return job["id"]

    class FakeGreenhouse(Connector):
        source = "greenhouse"

        def fetch_jobs(self, company):
            return FetchResult(http_status=200, jobs=[job(1)])

        def external_id(self, job):
            return str(job["id"])

    Collector(
        session_factory,
        {"greenhouse": FakeGreenhouse(), "ashby": FakeAshby()},
        request_delay_seconds=0,
    ).run([company("acme"), Company(name="Lemon", ats="ashby", board="lemon")])
    transformer.run()

    with session_factory() as s:
        rows = s.execute(
            select(CleanCompany.source, Job.title, Job.role_category, Job.location_raw)
            .join(CleanCompany, CleanCompany.company_id == Job.company_id)
            .order_by(CleanCompany.source)
        ).all()
    assert rows == [
        ("ashby", "Senior Data Engineer", "Data Engineering", "TLV (Israel)"),
        ("greenhouse", "Backend Engineer", "Backend", "Tel Aviv"),
    ]
    assert job_techs(session_factory)["a-1"] == {"Spark", "Snowflake"}
