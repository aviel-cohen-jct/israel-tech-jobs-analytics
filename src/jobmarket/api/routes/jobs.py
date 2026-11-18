"""/jobs: the jobs themselves, with filters and pages; /jobs/{job_id}: one job in full.

The SQL is written out with bind parameters (:city, :limit...): the values a client sends are
never pasted into the SQL text, so they cannot change what the query does (SQL injection).
"""

from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from jobmarket.api.deps import get_session
from jobmarket.api.errors import ApiError, ErrorResponse
from jobmarket.api.vocabulary import company_vocabulary

router = APIRouter(tags=["jobs"])

ERRORS = {422: {"model": ErrorResponse, "description": "A parameter is invalid or unknown"}}


class JobSummary(BaseModel):
    job_id: int
    title: str
    company: str
    city: str | None  # null: in Israel, but the ad names no city we recognize
    region: str | None
    role_category: str | None
    is_tech: bool | None
    seniority: str | None
    employment_type: str | None
    is_active: bool
    first_seen_date: date
    closed_date: date | None
    days_open: int
    days_open_exact: bool  # false: the job existed before we started watching ("at least")
    url: str | None


class JobPage(BaseModel):
    total: int  # how many jobs match, on all pages together
    limit: int
    offset: int
    items: list[JobSummary]


class JobDetail(JobSummary):
    source: str
    department: str | None
    location_raw: str | None  # the location exactly as the ad wrote it
    published_at: datetime | None
    technologies: list[str]
    description: str | None


SELECT_JOBS = """
SELECT f.job_id, f.title, c.company, l.city, l.region, f.role_category, f.is_tech,
       f.seniority, f.employment_type, f.is_active, f.first_seen_date, f.closed_date,
       f.days_open, f.days_open_exact, j.url
FROM analytics.fact_jobs f
JOIN analytics.dim_company c USING (company_id)
LEFT JOIN analytics.dim_location l USING (location_id)
JOIN clean.jobs j ON j.job_id = f.job_id
"""

HAS_TECHNOLOGY = """EXISTS (
    SELECT 1
    FROM clean.job_technologies jt
    JOIN clean.technologies t USING (technology_id)
    WHERE jt.job_id = f.job_id AND t.name = :technology
)"""


@router.get(
    "/jobs",
    response_model=JobPage,
    summary="Jobs, filtered and split into pages",
    responses=ERRORS,
)
def list_jobs(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    role: Annotated[str | None, Query(examples=["Backend"])] = None,
    city: Annotated[
        str | None, Query(description="English name or spelling", examples=["Tel Aviv"])
    ] = None,
    technology: Annotated[
        str | None, Query(description="Name or common spelling", examples=["k8s"])
    ] = None,
    company: Annotated[str | None, Query(examples=["Wiz"])] = None,
    is_tech: Annotated[bool | None, Query(description="true: tech roles only")] = None,
    status: Annotated[
        Literal["open", "closed", "all"], Query(description="Default: open jobs only")
    ] = "open",
    since: Annotated[
        date | None, Query(description="Only jobs we first saw on or after this date")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Jobs per page")] = 20,
    offset: Annotated[int, Query(ge=0, description="How many jobs to skip")] = 0,
) -> JobPage:
    vocab = request.app.state.vocabulary
    conditions: list[str] = []
    params: dict[str, object] = {}

    if status != "all":
        conditions.append("f.is_active = :active")
        params["active"] = status == "open"
    if role is not None:
        conditions.append("f.role_category = :role")
        params["role"] = vocab["role"].resolve(role)
    if city is not None:
        conditions.append("l.city = :city")
        params["city"] = vocab["city"].resolve(city)
    if technology is not None:
        conditions.append(HAS_TECHNOLOGY)
        params["technology"] = vocab["technology"].resolve(technology)
    if company is not None:
        names = session.execute(text("SELECT company FROM analytics.dim_company")).scalars()
        conditions.append("c.company = :company")
        params["company"] = company_vocabulary(names).resolve(company)
    if is_tech is not None:
        conditions.append("f.is_tech = :is_tech")
        params["is_tech"] = is_tech
    if since is not None:
        conditions.append("f.first_seen_date >= :since")
        params["since"] = since

    where = ("WHERE " + "\n  AND ".join(conditions)) if conditions else ""
    total = session.execute(
        text(f"SELECT count(*) FROM ({SELECT_JOBS} {where}) AS matching"), params
    ).scalar_one()
    rows = session.execute(
        text(
            f"{SELECT_JOBS} {where}\n"
            "ORDER BY f.first_seen_date DESC, f.job_id DESC\n"
            "LIMIT :limit OFFSET :offset"
        ),
        params | {"limit": limit, "offset": offset},
    ).mappings()
    return JobPage(
        total=total,
        limit=limit,
        offset=offset,
        items=[JobSummary.model_validate(dict(r)) for r in rows],
    )


@router.get(
    "/jobs/{job_id}",
    response_model=JobDetail,
    summary="One job in full: description, link and technologies",
    responses={404: {"model": ErrorResponse, "description": "No job with this id"}},
)
def get_job(job_id: int, session: Annotated[Session, Depends(get_session)]) -> JobDetail:
    row = (
        session.execute(
            text(
                """
            SELECT f.job_id, f.title, c.company, c.source, l.city, l.region, f.role_category,
                   f.is_tech, f.seniority, f.employment_type, f.is_active, f.first_seen_date,
                   f.closed_date, f.days_open, f.days_open_exact, j.url, j.department,
                   j.location_raw, j.published_at, j.description_text AS description
            FROM analytics.fact_jobs f
            JOIN analytics.dim_company c USING (company_id)
            LEFT JOIN analytics.dim_location l USING (location_id)
            JOIN clean.jobs j ON j.job_id = f.job_id
            WHERE f.job_id = :job_id
            """
            ),
            {"job_id": job_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise ApiError(404, f"job not found: {job_id}")
    technologies = (
        session.execute(
            text(
                """
            SELECT t.name
            FROM clean.job_technologies jt
            JOIN clean.technologies t USING (technology_id)
            WHERE jt.job_id = :job_id
            ORDER BY t.name
            """
            ),
            {"job_id": job_id},
        )
        .scalars()
        .all()
    )
    return JobDetail.model_validate(dict(row) | {"technologies": list(technologies)})
