import pytest
from sqlalchemy import text

from jobmarket.db import get_engine

pytestmark = pytest.mark.integration


def test_can_connect_to_postgres():
    with get_engine().connect() as conn:
        version = conn.execute(text("SELECT version()")).scalar_one()
    assert "PostgreSQL" in version
