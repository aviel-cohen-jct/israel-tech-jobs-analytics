"""The REST API (SRS section 6): read-only access to the clean and analytics layers.

    uv run jobmarket api          # then open http://127.0.0.1:8000/docs (Swagger)

All the heavy SQL lives in the analytics views; the endpoints choose a view, apply filters
and return JSON. The API never writes: every request runs in a read-only transaction.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

from jobmarket.api.errors import register_error_handlers
from jobmarket.api.routes import health
from jobmarket.db import get_engine, get_session_factory

DESCRIPTION = """
Israeli tech job market data, collected twice a day from the public job-board APIs of
Greenhouse, Ashby and Lever.

* **Dates** are in Israel time.
* **"Today"** is the last collection run that was processed, not the server clock.
* Every error has the same shape: `{"error": {"status": ..., "message": ..., "details": ...}}`.
"""


def create_app(session_factory: sessionmaker[Session] | None = None) -> FastAPI:
    """Builds the app. Tests pass their own session factory (the test database)."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if session_factory is not None:
            app.state.session_factory = session_factory
            yield
            return
        engine = get_engine()
        app.state.session_factory = get_session_factory(engine)
        yield
        engine.dispose()

    app = FastAPI(
        title="Israel Tech Jobs Analytics API",
        description=DESCRIPTION,
        version="0.1.0",
        lifespan=lifespan,
    )
    register_error_handlers(app)
    app.include_router(health.router)
    return app
