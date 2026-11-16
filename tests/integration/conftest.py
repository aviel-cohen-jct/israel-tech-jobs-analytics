"""Integration test setup.

Tests run against a separate database (default: <dev db name>_test on the same server),
so they never touch development data. The schema is created with our real Alembic migrations,
which also verifies the migrations themselves.
"""

from argparse import Namespace

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from jobmarket.config import get_settings
from jobmarket.connectors.base import Connector, FetchResult
from jobmarket.db import get_session_factory


def _test_db_url() -> str:
    settings = get_settings()
    if settings.test_database_url:
        return settings.test_database_url
    url = make_url(settings.database_url)
    return url.set(database=f"{url.database}_test").render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def test_engine():
    url = make_url(_test_db_url())

    # Create the test database if needed (connect to the server's default "postgres" DB).
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()

    url_str = url.render_as_string(hide_password=False)
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.cmd_opts = Namespace(x=[f"db_url={url_str}"])
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(url_str)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(test_engine):
    with test_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE raw.job_payloads, raw.source_fetches, raw.ingestion_runs, "
                "clean.job_technologies, clean.jobs, clean.companies, clean.locations, "
                "clean.technologies, clean.etl_state "
                "RESTART IDENTITY CASCADE"
            )
        )
    return get_session_factory(test_engine)


class FakeConnector(Connector):
    """Returns whatever jobs we put in self.jobs[company_key]; raises if we put an exception."""

    source = "greenhouse"

    def __init__(self):
        self.jobs: dict[str, list[dict] | Exception] = {}

    def fetch_jobs(self, company):
        value = self.jobs[company.key]
        if isinstance(value, Exception):
            raise value
        return FetchResult(http_status=200, jobs=value)

    def external_id(self, job):
        return str(job["id"])


@pytest.fixture
def fake():
    return FakeConnector()
