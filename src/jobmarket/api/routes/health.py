from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from jobmarket.api.deps import get_session
from jobmarket.api.errors import ErrorResponse

router = APIRouter(tags=["health"])


class Health(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]
    last_run_at: datetime | None  # the last collection run processed; null before the first
    as_of_date: date | None  # "today" for every report (Israel time)
    data_since: date | None  # the first collection run


@router.get(
    "/health",
    response_model=Health,
    summary="Is the API alive, and how fresh is the data?",
    responses={503: {"model": ErrorResponse, "description": "The database is unreachable"}},
)
def get_health(session: Annotated[Session, Depends(get_session)]) -> Health:
    row = session.execute(
        text("SELECT as_of, as_of_date, data_since FROM analytics.data_freshness")
    ).first()
    return Health(
        status="ok",
        database="ok",
        last_run_at=row.as_of if row else None,
        as_of_date=row.as_of_date if row else None,
        data_since=row.data_since if row else None,
    )
