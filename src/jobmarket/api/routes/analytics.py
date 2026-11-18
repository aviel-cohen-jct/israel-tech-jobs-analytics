"""/analytics/...: the ready-made reports. Each endpoint reads one analytics view.

The numbers are computed in the views (migrations/versions/..._analytics_schema.py), so the
API and Power BI always show the same figures.
"""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from jobmarket.api.deps import get_session
from jobmarket.api.errors import ApiError, ErrorResponse

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _rows(session: Session, sql: str, **params) -> list[dict]:
    return [dict(r) for r in session.execute(text(sql), params).mappings()]


# ------------------------------------------------------------------ overview


class Overview(BaseModel):
    as_of_date: date = Field(description='"Today": the date of the last processed run')
    data_since: date = Field(description="The date of the first collection run")
    open_jobs: int
    open_tech_jobs: int
    hiring_companies: int = Field(description="Companies with at least one open job")
    opened_last_7_days: int = Field(
        description="Jobs we saw appear. Jobs that existed before we started watching a "
        "company are not counted: we do not know when they opened"
    )
    closed_last_7_days: int


@router.get(
    "/overview",
    response_model=Overview,
    summary="The headline numbers",
    responses={404: {"model": ErrorResponse, "description": "No data processed yet"}},
)
def overview(session: Annotated[Session, Depends(get_session)]) -> Overview:
    rows = _rows(session, "SELECT * FROM analytics.kpi_overview")
    if not rows:
        raise ApiError(404, "no data yet: no collection run has been processed")
    return Overview.model_validate(rows[0])


# ------------------------------------------------------------------ roles


class RoleCount(BaseModel):
    role_category: str
    is_tech: bool
    open_jobs: int
    pct_of_open_jobs: float


@router.get("/roles", response_model=list[RoleCount], summary="Open jobs by role")
def roles(session: Annotated[Session, Depends(get_session)]) -> list[RoleCount]:
    rows = _rows(
        session,
        "SELECT * FROM analytics.jobs_by_role ORDER BY open_jobs DESC, role_category",
    )
    return [RoleCount.model_validate(r) for r in rows]


# ------------------------------------------------------------------ technologies


class TechnologyRank(BaseModel):
    rank: int = Field(description="Ties share a place: 1, 1, 3")
    technology: str
    category: str
    open_jobs: int = Field(description="Open jobs that mention it")
    pct: float = Field(description="Percent of base_jobs")


class TechnologyRanking(BaseModel):
    role: str | None = Field(description="null: all open jobs")
    base_jobs: int = Field(description="How many open jobs the percentages are based on")
    items: list[TechnologyRank]


@router.get(
    "/technologies",
    response_model=TechnologyRanking,
    summary="The most requested technologies, overall or within one role",
    responses={422: {"model": ErrorResponse, "description": "Unknown role or bad limit"}},
)
def technologies(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    role: Annotated[str | None, Query(examples=["Backend"])] = None,
    limit: Annotated[
        int, Query(ge=1, le=200, description="Top places to return; ties are kept together")
    ] = 20,
) -> TechnologyRanking:
    if role is None:
        base = session.execute(
            text("SELECT count(*) FROM analytics.fact_jobs WHERE is_active")
        ).scalar_one()
        rows = _rows(
            session,
            """
            SELECT * FROM (
                SELECT rank() OVER (ORDER BY open_jobs DESC) AS rank,
                       technology, category, open_jobs, pct_of_open_jobs AS pct
                FROM analytics.top_technologies
            ) ranked
            WHERE rank <= :limit
            ORDER BY rank, technology
            """,
            limit=limit,
        )
    else:
        role = request.app.state.vocabulary["role"].resolve(role)
        base = session.execute(
            text(
                "SELECT count(*) FROM analytics.fact_jobs WHERE is_active AND role_category = :role"
            ),
            {"role": role},
        ).scalar_one()
        rows = _rows(
            session,
            """
            SELECT rank_in_role AS rank, technology, category, open_jobs,
                   pct_of_role_jobs AS pct
            FROM analytics.technologies_by_role
            WHERE role_category = :role AND rank_in_role <= :limit
            ORDER BY rank, technology
            """,
            role=role,
            limit=limit,
        )
    return TechnologyRanking(
        role=role, base_jobs=base, items=[TechnologyRank.model_validate(r) for r in rows]
    )


# ------------------------------------------------------------------ locations


class CityCount(BaseModel):
    city: str = Field(description='"Unknown city": in Israel, but the ad names no city')
    region: str
    open_jobs: int
    open_tech_jobs: int
    pct_of_open_jobs: float


@router.get("/locations", response_model=list[CityCount], summary="Open jobs by city")
def locations(session: Annotated[Session, Depends(get_session)]) -> list[CityCount]:
    rows = _rows(session, "SELECT * FROM analytics.jobs_by_city ORDER BY open_jobs DESC, city")
    return [CityCount.model_validate(r) for r in rows]


# ------------------------------------------------------------------ trends

# Chosen from this fixed list, never from the client's text.
PERIOD_START = {
    "day": "d.date",
    "week": "d.week_start",  # the Israeli week starts on Sunday
    "month": "date_trunc('month', d.date)::date",
}


class TrendPoint(BaseModel):
    period_start: date
    days_with_data: int = Field(
        description="Days of this period we have data for. Fewer than the full period means "
        "the period is partial (it started before our first run or is still going)"
    )
    opened: int = Field(description="Jobs we saw appear during the period")
    closed: int
    open_at_end: int = Field(description="Open jobs on the last day of the period")


@router.get(
    "/trends",
    response_model=list[TrendPoint],
    summary="Jobs opened, closed and open over time",
    responses={422: {"model": ErrorResponse, "description": "Unknown period"}},
)
def trends(
    session: Annotated[Session, Depends(get_session)],
    period: Annotated[Literal["day", "week", "month"], Query()] = "day",
) -> list[TrendPoint]:
    start = PERIOD_START[period]
    rows = _rows(
        session,
        f"""
        SELECT {start} AS period_start,
               count(*) AS days_with_data,
               sum(t.opened) AS opened,
               sum(t.closed) AS closed,
               (array_agg(t.open_jobs ORDER BY t.date DESC))[1] AS open_at_end
        FROM analytics.daily_trend t
        JOIN analytics.dim_date d USING (date)
        GROUP BY 1
        ORDER BY 1
        """,
    )
    return [TrendPoint.model_validate(r) for r in rows]


# ------------------------------------------------------------------ time open


class TimeOpen(BaseModel):
    closed_jobs: int = Field(description="How many jobs this row is based on")
    avg_days_open: float | None
    median_days_open: float | None


class RoleTimeOpen(TimeOpen):
    role_category: str


class TimeOpenReport(BaseModel):
    overall: TimeOpen
    by_role: list[RoleTimeOpen]


@router.get(
    "/time-open",
    response_model=TimeOpenReport,
    summary="How long jobs stay open, from jobs we saw both open and close",
    description="Only exact durations count: jobs that existed before we started watching "
    "their company are left out. Check closed_jobs before trusting a number.",
)
def time_open(session: Annotated[Session, Depends(get_session)]) -> TimeOpenReport:
    overall = _rows(
        session,
        """
        SELECT count(*) AS closed_jobs,
               round(avg(days_open), 1) AS avg_days_open,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY days_open) AS median_days_open
        FROM analytics.fact_jobs
        WHERE NOT is_active AND days_open_exact
        """,
    )[0]
    by_role = _rows(
        session,
        "SELECT * FROM analytics.days_open_by_role ORDER BY closed_jobs DESC, role_category",
    )
    return TimeOpenReport(
        overall=TimeOpen.model_validate(overall),
        by_role=[RoleTimeOpen.model_validate(r) for r in by_role],
    )
