"""SQLAlchemy models.

Raw layer (schema "raw"): stores what the sources returned, as-is.
It is intentionally simple and independent of the other layers:
companies are identified by (source, company_key) text, not by a foreign key
to a companies table. See SRS D-12 and section 5.1.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Predictable constraint names, so Alembic migrations are stable.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class IngestionRun(Base):
    """One execution of the collector (all companies)."""

    __tablename__ = "ingestion_runs"
    __table_args__ = {"schema": "raw"}

    run_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # running | success | partial | failed
    status: Mapped[str] = mapped_column(String(20), default="running")
    # development | production
    environment: Mapped[str] = mapped_column(String(20))
    db_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    stats: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class SourceFetch(Base):
    """One request to one company's job board within a run."""

    __tablename__ = "source_fetches"
    __table_args__ = (
        Index("ix_source_fetches_company", "source", "company_key", "fetched_at"),
        {"schema": "raw"},
    )

    fetch_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("raw.ingestion_runs.run_id"))
    source: Mapped[str] = mapped_column(String(30))
    company_key: Mapped[str] = mapped_column(String(200))
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    success: Mapped[bool] = mapped_column(Boolean)
    http_status: Mapped[int | None] = mapped_column(Integer)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    jobs_count: Mapped[int | None] = mapped_column(Integer)
    # IDs of all jobs present in this fetch. Lets us rebuild which jobs were open on each day.
    seen_external_ids: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    new_payloads: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)


class JobPayload(Base):
    """The full JSON of a job, stored only when the job is new or its content changed."""

    __tablename__ = "job_payloads"
    __table_args__ = (
        UniqueConstraint(
            "source",
            "company_key",
            "external_id",
            "content_hash",
            name="uq_job_payloads_version",
        ),
        {"schema": "raw"},
    )

    payload_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source: Mapped[str] = mapped_column(String(30))
    company_key: Mapped[str] = mapped_column(String(200))
    external_id: Mapped[str] = mapped_column(String(200))
    content_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    first_fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    fetch_id: Mapped[int] = mapped_column(ForeignKey("raw.source_fetches.fetch_id"))
