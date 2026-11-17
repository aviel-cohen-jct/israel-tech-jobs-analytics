"""Shared building blocks for the endpoints."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker


@contextmanager
def read_only_session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """A session whose transaction cannot write: PostgreSQL itself rejects any change.

    Even a bug in an endpoint cannot modify the data.
    """
    with session_factory() as session:
        session.execute(text("SET TRANSACTION READ ONLY"))
        yield session


def get_session(request: Request) -> Iterator[Session]:
    """FastAPI dependency: one read-only session per request, closed when the request ends."""
    with read_only_session(request.app.state.session_factory) as session:
        yield session
