"""last 7 days flags in fact_jobs

Two yes/no columns on every job: opened_last_7_days and closed_last_7_days. The rule for
"opened" (only jobs we saw appear, not jobs that were already there when we started watching
their company) now lives in one place, fact_jobs. kpi_overview (the API) and the Power BI
dashboard both count these columns, so they always agree.

CREATE OR REPLACE keeps the views and their privileges (the powerbi_reader role keeps its
SELECT). Postgres allows it because the new columns are added at the end.

Revision ID: 10178931ff8f
Revises: 3a975587d778
Create Date: 2026-11-22 15:37:03.491187

"""
import importlib.util
from collections.abc import Sequence
from pathlib import Path

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '10178931ff8f'
down_revision: str | Sequence[str] | None = '3a975587d778'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# The same columns as before, plus the two flags at the end. "Today" comes from
# data_freshness (one row). LEFT JOIN: before the first transform data_freshness is empty,
# and the jobs must not disappear; the flags are then simply false.
FACT_JOBS = """
CREATE OR REPLACE VIEW analytics.fact_jobs AS
SELECT
    j.job_id,
    j.company_id,
    j.location_id,
    j.title,
    j.role_category,
    j.is_tech,
    j.seniority,
    j.employment_type,
    j.is_active,
    (j.first_seen_at AT TIME ZONE 'Asia/Jerusalem')::date AS first_seen_date,
    (j.closed_at AT TIME ZONE 'Asia/Jerusalem')::date AS closed_date,
    (COALESCE(j.closed_at, j.last_seen_at) AT TIME ZONE 'Asia/Jerusalem')::date
        - (j.first_seen_at AT TIME ZONE 'Asia/Jerusalem')::date AS days_open,
    NOT j.seen_in_first_run AS days_open_exact,
    COALESCE(
        NOT j.seen_in_first_run
        AND (j.first_seen_at AT TIME ZONE 'Asia/Jerusalem')::date > f.as_of_date - 7,
        false
    ) AS opened_last_7_days,
    COALESCE(
        (j.closed_at AT TIME ZONE 'Asia/Jerusalem')::date > f.as_of_date - 7,
        false
    ) AS closed_last_7_days
FROM clean.jobs j
LEFT JOIN analytics.data_freshness f ON true
"""

# Same columns as before; the rule is no longer written here, only counted.
KPI_OVERVIEW = """
CREATE OR REPLACE VIEW analytics.kpi_overview AS
SELECT
    f.as_of_date,
    f.data_since,
    count(j.job_id) FILTER (WHERE j.is_active) AS open_jobs,
    count(j.job_id) FILTER (WHERE j.is_active AND j.is_tech) AS open_tech_jobs,
    count(DISTINCT j.company_id) FILTER (WHERE j.is_active) AS hiring_companies,
    count(j.job_id) FILTER (WHERE j.opened_last_7_days) AS opened_last_7_days,
    count(j.job_id) FILTER (WHERE j.closed_last_7_days) AS closed_last_7_days
FROM analytics.data_freshness f
LEFT JOIN analytics.fact_jobs j ON true
GROUP BY f.as_of_date, f.data_since
"""


def upgrade() -> None:
    op.execute(FACT_JOBS)
    op.execute(KPI_OVERVIEW)


def downgrade() -> None:
    # A view cannot lose columns with CREATE OR REPLACE, so rebuild the schema exactly as the
    # previous migration created it. Note: this drops the views, and with them the
    # powerbi_reader privileges (see README to grant them again).
    path = Path(__file__).with_name("2026_11_16-3a975587d778_analytics_schema.py")
    spec = importlib.util.spec_from_file_location("analytics_schema_previous", path)
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    previous.downgrade()
    previous.upgrade()
