"""SQLAlchemy models.

Raw layer (schema "raw"): stores what the sources returned, as-is.
It is intentionally simple and independent of the other layers:
companies are identified by (source, company_key) text, not by a foreign key
to a companies table. See SRS D-12 and section 5.1.

Clean layer (schema "clean"): one row per Israeli job, with its lifecycle.
Built only from the raw layer by jobmarket.transform, and can be rebuilt from it (D-14).
See SRS section 5.2.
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
    # Indexed: the ETL reads "payloads stored by this fetch".
    fetch_id: Mapped[int] = mapped_column(
        ForeignKey("raw.source_fetches.fetch_id"), index=True
    )


# --------------------------------------------------------------------------------------
# Clean layer
# --------------------------------------------------------------------------------------


class CleanCompany(Base):
    """A company we collect from. Created by the ETL from the raw layer.

    Named CleanCompany so it is not confused with jobmarket.companies.Company (the YAML entry).
    """

    __tablename__ = "companies"
    __table_args__ = (
        UniqueConstraint("source", "company_key", name="uq_companies_source_key"),
        {"schema": "clean"},
    )

    company_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(30))
    company_key: Mapped[str] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(200))


class Location(Base):
    """A canonical Israeli city. Loaded from config/locations.yaml."""

    __tablename__ = "locations"
    __table_args__ = {"schema": "clean"}

    location_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    city: Mapped[str] = mapped_column(String(100), unique=True)
    region: Mapped[str] = mapped_column(String(50))


class Job(Base):
    """One job (not one version of it), with its lifecycle (D-03, D-04, D-05).

    All timestamps except published_at come from the collection run that produced them,
    never from the clock, so a rebuild gives identical results (D-14).
    """

    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("company_id", "external_id", name="uq_jobs_company_external"),
        Index("ix_jobs_company_active", "company_id", "is_active"),
        {"schema": "clean"},
    )

    job_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("clean.companies.company_id"))
    external_id: Mapped[str] = mapped_column(String(200))

    title: Mapped[str] = mapped_column(Text)
    location_raw: Mapped[str | None] = mapped_column(Text)  # as the source wrote it
    location_id: Mapped[int | None] = mapped_column(
        ForeignKey("clean.locations.location_id")
    )  # null = Israeli, but the city was not recognized
    department: Mapped[str | None] = mapped_column(Text)  # informational only
    description_text: Mapped[str | None] = mapped_column(Text)  # HTML removed
    url: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Classification by title (config/roles.yaml). Null only in rows written before
    # these columns existed, until the next transform rebuilds them.
    role_category: Mapped[str | None] = mapped_column(String(50))
    is_tech: Mapped[bool | None] = mapped_column(Boolean)
    seniority: Mapped[str | None] = mapped_column(String(30))
    employment_type: Mapped[str | None] = mapped_column(String(20))

    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean)
    # True if the job already existed in the company's first successful fetch,
    # so first_seen_at is not its real opening date (D-05).
    seen_in_first_run: Mapped[bool] = mapped_column(Boolean)

    content_hash: Mapped[str] = mapped_column(String(64))  # of the current raw version
    content_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CleanTechnology(Base):
    """A named technology, with its family (category). Loaded from config/technologies.yaml."""

    __tablename__ = "technologies"
    __table_args__ = {"schema": "clean"}

    technology_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    category: Mapped[str] = mapped_column(String(50))


class JobTechnology(Base):
    """Link table (many-to-many): one row per (job, technology mentioned in that job).

    A job mentions many technologies, and a technology is mentioned by many jobs,
    so neither table can hold the other's id in a single column.
    """

    __tablename__ = "job_technologies"
    __table_args__ = (
        Index("ix_job_technologies_technology", "technology_id"),
        {"schema": "clean"},
    )

    # Deleting a job deletes its links (ON DELETE CASCADE).
    job_id: Mapped[int] = mapped_column(
        ForeignKey("clean.jobs.job_id", ondelete="CASCADE"), primary_key=True
    )
    technology_id: Mapped[int] = mapped_column(
        ForeignKey("clean.technologies.technology_id"), primary_key=True
    )


class EtlState(Base):
    """Single row: the last collection run the ETL has processed (D-14)."""

    __tablename__ = "etl_state"
    __table_args__ = {"schema": "clean"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # always 1
    last_run_id: Mapped[int] = mapped_column(BigInteger)
    # Hash of the rules (locations.yaml, roles.yaml, ETL_VERSION) the clean layer was built with.
    # When the rules change, the next transform rebuilds everything automatically.
    rules_fingerprint: Mapped[str | None] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
