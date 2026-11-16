"""analytics schema: views for reports (SRS phase 5)

A star schema over the clean layer: one fact view (fact_jobs), dimension views around it
(company, location, technology, date), and ready-made report views on top.

Plain views, not materialized (Q-04): the data is small, so every read is computed fresh
and there is no refresh step to forget.

No view uses the clock (now() / current_date). "Today" is the start time of the last run the
ETL processed (data_freshness), so the reports describe what we actually saw (D-14).

Revision ID: 3a975587d778
Revises: 3b2c5ff37676
Create Date: 2026-11-16 15:36:10.634753

"""
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '3a975587d778'
down_revision: str | Sequence[str] | None = '3b2c5ff37676'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# ------------------------------------------------------------------ fact

# One row per Israeli job. Dates are in Israel time, so "a job opened on Monday" means
# Monday in Israel. days_open counts until the job closed, or until the last run that saw it
# (not until "now", so the numbers do not grow by themselves if collection stops).
# If we saw the job already in our first look at its company, it opened before we started
# watching: days_open is then only a minimum ("at least"), and days_open_exact is false.
FACT_JOBS = """
CREATE VIEW analytics.fact_jobs AS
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
    NOT j.seen_in_first_run AS days_open_exact
FROM clean.jobs j
"""

# ------------------------------------------------------------------ dimensions

DIM_COMPANY = """
CREATE VIEW analytics.dim_company AS
SELECT company_id, name AS company, source
FROM clean.companies
"""

DIM_LOCATION = """
CREATE VIEW analytics.dim_location AS
SELECT location_id, city, region
FROM clean.locations
"""

DIM_TECHNOLOGY = """
CREATE VIEW analytics.dim_technology AS
SELECT technology_id, name AS technology, category
FROM clean.technologies
"""

# Many-to-many: a job mentions many technologies. Exposed as-is for Power BI.
BRIDGE_JOB_TECHNOLOGIES = """
CREATE VIEW analytics.bridge_job_technologies AS
SELECT job_id, technology_id
FROM clean.job_technologies
"""

# "Today" for the reports: the last run the ETL processed. data_since: our first run ever.
# No rows until the first transform.
DATA_FRESHNESS = """
CREATE VIEW analytics.data_freshness AS
SELECT
    r.started_at AS as_of,
    (r.started_at AT TIME ZONE 'Asia/Jerusalem')::date AS as_of_date,
    (SELECT (min(started_at) AT TIME ZONE 'Asia/Jerusalem')::date
     FROM raw.ingestion_runs) AS data_since
FROM clean.etl_state s
JOIN raw.ingestion_runs r ON r.run_id = s.last_run_id
"""

# One row per day we have data for. The Israeli week starts on Sunday; the weekend is
# Friday and Saturday (isodow 5 and 6).
DIM_DATE = """
CREATE VIEW analytics.dim_date AS
SELECT
    d::date AS date,
    extract(year FROM d)::int AS year,
    extract(month FROM d)::int AS month,
    to_char(d, 'YYYY-MM') AS year_month,
    (d::date - extract(dow FROM d)::int) AS week_start,
    extract(isodow FROM d)::int AS day_of_week,
    trim(to_char(d, 'Day')) AS day_name,
    extract(isodow FROM d) IN (5, 6) AS is_weekend
FROM analytics.data_freshness f,
     generate_series(f.data_since, f.as_of_date, interval '1 day') AS d
"""

# ------------------------------------------------------------------ reports

# The headline numbers, in one row. "Opened" counts only jobs we saw appear: a job that was
# already there when we started watching a company did not open on that day.
KPI_OVERVIEW = """
CREATE VIEW analytics.kpi_overview AS
SELECT
    f.as_of_date,
    f.data_since,
    count(j.job_id) FILTER (WHERE j.is_active) AS open_jobs,
    count(j.job_id) FILTER (WHERE j.is_active AND j.is_tech) AS open_tech_jobs,
    count(DISTINCT j.company_id) FILTER (WHERE j.is_active) AS hiring_companies,
    count(j.job_id) FILTER (
        WHERE j.days_open_exact AND j.first_seen_date > f.as_of_date - 7
    ) AS opened_last_7_days,
    count(j.job_id) FILTER (WHERE j.closed_date > f.as_of_date - 7) AS closed_last_7_days
FROM analytics.data_freshness f
LEFT JOIN analytics.fact_jobs j ON true
GROUP BY f.as_of_date, f.data_since
"""

JOBS_BY_ROLE = """
CREATE VIEW analytics.jobs_by_role AS
SELECT
    role_category,
    bool_or(is_tech) AS is_tech,
    count(*) AS open_jobs,
    round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct_of_open_jobs
FROM analytics.fact_jobs
WHERE is_active
GROUP BY role_category
"""

# LEFT JOIN keeps the Israeli jobs whose city we did not recognize.
JOBS_BY_CITY = """
CREATE VIEW analytics.jobs_by_city AS
SELECT
    COALESCE(l.city, 'Unknown city') AS city,
    COALESCE(l.region, 'Unknown') AS region,
    count(*) AS open_jobs,
    count(*) FILTER (WHERE j.is_tech) AS open_tech_jobs,
    round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct_of_open_jobs
FROM analytics.fact_jobs j
LEFT JOIN clean.locations l USING (location_id)
WHERE j.is_active
GROUP BY l.city, l.region
"""

TOP_TECHNOLOGIES = """
CREATE VIEW analytics.top_technologies AS
SELECT
    t.name AS technology,
    t.category,
    count(*) AS open_jobs,
    round(100.0 * count(*) / (SELECT count(*) FROM analytics.fact_jobs WHERE is_active), 1)
        AS pct_of_open_jobs
FROM analytics.fact_jobs j
JOIN clean.job_technologies jt USING (job_id)
JOIN clean.technologies t USING (technology_id)
WHERE j.is_active
GROUP BY t.name, t.category
"""

# For each role, its technologies ranked: "what does a Backend job ask for?"
TECHNOLOGIES_BY_ROLE = """
CREATE VIEW analytics.technologies_by_role AS
WITH role_jobs AS (
    SELECT role_category, count(*) AS jobs
    FROM analytics.fact_jobs
    WHERE is_active
    GROUP BY role_category
)
SELECT
    j.role_category,
    t.name AS technology,
    t.category,
    count(*) AS open_jobs,
    round(100.0 * count(*) / max(r.jobs), 1) AS pct_of_role_jobs,
    rank() OVER (PARTITION BY j.role_category ORDER BY count(*) DESC) AS rank_in_role
FROM analytics.fact_jobs j
JOIN clean.job_technologies jt USING (job_id)
JOIN clean.technologies t USING (technology_id)
JOIN role_jobs r USING (role_category)
WHERE j.is_active
GROUP BY j.role_category, t.name, t.category
"""

# One row per day. open_jobs: how many were open at the end of that day. opened: only jobs
# we saw appear. Caveat: a company added to our list later adds its jobs to open_jobs from
# the day we added it - that is our coverage growing, not the market.
DAILY_TREND = """
CREATE VIEW analytics.daily_trend AS
SELECT
    d.date,
    count(j.job_id) FILTER (
        WHERE j.closed_date IS NULL OR j.closed_date > d.date
    ) AS open_jobs,
    count(j.job_id) FILTER (
        WHERE j.days_open_exact AND j.first_seen_date = d.date
    ) AS opened,
    count(j.job_id) FILTER (WHERE j.closed_date = d.date) AS closed
FROM analytics.dim_date d
LEFT JOIN analytics.fact_jobs j ON j.first_seen_date <= d.date
GROUP BY d.date
"""

# How long jobs stay open, from closed jobs whose opening we saw (exact durations only).
DAYS_OPEN_BY_ROLE = """
CREATE VIEW analytics.days_open_by_role AS
SELECT
    role_category,
    count(*) AS closed_jobs,
    round(avg(days_open), 1) AS avg_days_open,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY days_open) AS median_days_open
FROM analytics.fact_jobs
WHERE NOT is_active AND days_open_exact
GROUP BY role_category
"""

# In dependency order (a view must exist before a view that reads it).
VIEWS = [
    FACT_JOBS,
    DIM_COMPANY,
    DIM_LOCATION,
    DIM_TECHNOLOGY,
    BRIDGE_JOB_TECHNOLOGIES,
    DATA_FRESHNESS,
    DIM_DATE,
    KPI_OVERVIEW,
    JOBS_BY_ROLE,
    JOBS_BY_CITY,
    TOP_TECHNOLOGIES,
    TECHNOLOGIES_BY_ROLE,
    DAILY_TREND,
    DAYS_OPEN_BY_ROLE,
]


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS analytics")
    for view in VIEWS:
        op.execute(view)


def downgrade() -> None:
    # The schema holds only these views, so dropping it with everything in it is safe.
    op.execute("DROP SCHEMA IF EXISTS analytics CASCADE")
