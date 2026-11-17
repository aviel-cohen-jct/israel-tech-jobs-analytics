"""API skeleton: /health, the uniform error format, and the read-only guarantee.

TestClient sends real HTTP requests to the app, in memory (no server, no network),
against the test database.
"""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import InternalError

from jobmarket.api import create_app
from jobmarket.api.deps import read_only_session
from jobmarket.db import get_engine, get_session_factory
from jobmarket.db.models import EtlState, IngestionRun


@pytest.fixture
def client(session_factory):
    with TestClient(create_app(session_factory)) as c:
        yield c


def test_health_before_any_data(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "last_run_at": None,
        "as_of_date": None,
        "data_since": None,
    }


def test_health_reports_how_fresh_the_data_is(client, session_factory):
    with session_factory.begin() as session:
        first = IngestionRun(
            started_at=datetime(2026, 11, 9, 12, tzinfo=UTC), status="success", environment="t"
        )
        last = IngestionRun(
            started_at=datetime(2026, 11, 17, 21, 30, tzinfo=UTC), status="success", environment="t"
        )
        session.add_all([first, last])
        session.flush()
        session.add(EtlState(id=1, last_run_id=last.run_id, rules_fingerprint="x"))

    body = client.get("/health").json()
    assert datetime.fromisoformat(body["last_run_at"]) == datetime(2026, 11, 17, 21, 30, tzinfo=UTC)
    assert body["as_of_date"] == "2026-11-17"  # 23:30 in Israel: still the 17th
    assert body["data_since"] == "2026-11-09"


def test_unknown_url_uses_the_error_format(client):
    response = client.get("/no-such-thing")
    assert response.status_code == 404
    assert response.json() == {"error": {"status": 404, "message": "Not Found", "details": None}}


def test_database_down_is_a_clear_503():
    # Nothing listens on port 1: every connection attempt fails.
    engine = get_engine("postgresql+psycopg://user:pw@127.0.0.1:1/none?connect_timeout=2")
    with TestClient(create_app(get_session_factory(engine))) as client:
        response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["error"]["message"] == "database unavailable"


def test_sessions_cannot_write(session_factory):
    """The API's guarantee: even a buggy endpoint cannot change the data."""
    with read_only_session(session_factory) as session, pytest.raises(InternalError) as err:
        session.execute(text("DELETE FROM clean.jobs"))
    assert "read-only transaction" in str(err.value)


def test_swagger_lists_the_endpoints(client):
    spec = client.get("/openapi.json").json()
    assert "/health" in spec["paths"]
    assert client.get("/docs").status_code == 200
