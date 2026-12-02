# Data dictionary

The `analytics` schema is what the Power BI dashboard and the REST API read. It is made of PostgreSQL views over the `clean` layer, so every read is computed from the current data and nothing needs to be refreshed by hand.

## Conventions

- **"Today" is the last collection run that was processed,** not the clock. If collection stops, the numbers stop with it instead of drifting.
- **Dates are in Israel time** (`Asia/Jerusalem`). A job that appeared at 01:00 on Tuesday in Israel opened on Tuesday.
- **"Open" means the job was listed in the company's last successful fetch.** A failed fetch never closes jobs.
- **Only jobs located in Israel** are in the `clean` layer, and therefore here.
- **"Engineering and data role"** in the dashboard is the column `is_tech` here.

## Star schema

```mermaid
erDiagram
    fact_jobs }o--|| dim_company : company_id
    fact_jobs }o--o| dim_location : location_id
    fact_jobs ||--o{ bridge_job_technologies : job_id
    bridge_job_technologies }o--|| dim_technology : technology_id
```

`dim_date` and `data_freshness` stand on their own: `dim_date` has one row per day of collection, and `data_freshness` has the single row that defines "today".

## Fact table

### `fact_jobs`

One row per job, open or closed.

| Column | Type | Meaning |
|---|---|---|
| `job_id` | integer | Unique job id |
| `company_id` | integer | The company (`dim_company`) |
| `location_id` | integer | The city (`dim_location`). Empty when the posting names no city we recognize, such as "Israel" |
| `title` | text | The job title, as the company wrote it |
| `role_category` | text | The field of work, from the title: `Backend`, `Product`, `AI Engineering`, and so on. Rules: `config/roles.yaml` |
| `is_tech` | boolean | True for engineering and data roles, false for business roles |
| `seniority` | text | From the title: `Junior`, `Senior`, `Team Lead`, `Director+`, and so on. `Not specified` when the title does not say |
| `employment_type` | text | `Full-time`, `Part-time` or `Temporary` |
| `is_active` | boolean | Open as of "today" |
| `first_seen_date` | date | The day we first saw the job |
| `closed_date` | date | The day it disappeared from the company's listing. Empty while open |
| `days_open` | integer | Days from `first_seen_date` to `closed_date`, or to the last day it was seen if still open |
| `days_open_exact` | boolean | False when the job already existed on our first look at its company. `days_open` is then only a minimum |
| `opened_last_7_days` | boolean | Appeared in the 7 days up to "today", and was not already there on our first look at its company |
| `closed_last_7_days` | boolean | Closed in the 7 days up to "today" |

## Dimension tables

### `dim_company`

| Column | Type | Meaning |
|---|---|---|
| `company_id` | integer | Unique company id |
| `company` | text | Display name |
| `source` | text | The applicant tracking system it publishes through: `greenhouse`, `ashby` or `lever` |
| `mentions_hybrid` | boolean | At least one of its open jobs describes hybrid work ("hybrid work model", "Hybrid position", "#LI-Hybrid"). Measured per company, because companies mention it in only some of their postings. False means "not mentioned", not "on-site" |

### `dim_location`

| Column | Type | Meaning |
|---|---|---|
| `location_id` | integer | Unique city id |
| `city` | text | City name in English, such as `Tel Aviv-Yafo`. Rules: `config/locations.yaml` |
| `region` | text | `Center`, `Sharon`, `Jerusalem`, `North` or `South` |

### `dim_technology`

| Column | Type | Meaning |
|---|---|---|
| `technology_id` | integer | Unique technology id |
| `technology` | text | Name, such as `Python` or `LangChain`. Rules: `config/technologies.yaml` |
| `category` | text | Family, such as `Languages`, `Cloud` or `AI & ML` |

### `bridge_job_technologies`

Links jobs to the technologies their title or description mentions. One row per job and technology. A job that mentions `Python` and `AWS` has two rows, so a job is counted once per technology, and percentages across technologies add up to more than 100%.

| Column | Type | Meaning |
|---|---|---|
| `job_id` | integer | The job (`fact_jobs`) |
| `technology_id` | integer | The technology (`dim_technology`) |

### `dim_date`

One row per day, from the first day of collection to "today".

| Column | Type | Meaning |
|---|---|---|
| `date` | date | The day |
| `year`, `month` | integer | |
| `year_month` | text | Such as `2026-11` |
| `week_start` | date | The Sunday that starts the Israeli week |
| `day_of_week` | integer | 1 = Monday ... 7 = Sunday |
| `day_name` | text | Such as `Friday` |
| `is_weekend` | boolean | Friday or Saturday |

### `data_freshness`

A single row. Empty before the first processing run.

| Column | Type | Meaning |
|---|---|---|
| `as_of` | timestamp | When the last processed collection run started. This is "today" for every report |
| `as_of_date` | date | The same, as a date in Israel time |
| `data_since` | date | The day of the first collection run |

## Report views

Ready-made answers, used mainly by the API. They all count open jobs only, unless stated.

| View | One row per | What it answers |
|---|---|---|
| `kpi_overview` | (single row) | Open jobs, engineering and data jobs, hiring companies, opened and closed in the last 7 days |
| `jobs_by_role` | field of work | Open jobs per field, and its share of all open jobs |
| `jobs_by_city` | city | Open jobs per city. Jobs with no recognized city are grouped as `Unknown city` |
| `top_technologies` | technology | In how many open jobs, and in what share of them, each technology is mentioned |
| `technologies_by_role` | field and technology | The same within each field, ranked: "what does a Backend job ask for?" |
| `daily_trend` | day | Jobs open at the end of each day, opened that day, closed that day. A company added to the collection later adds its jobs on the day it was added: that is our coverage growing, not the market |
| `days_open_by_role` | field of work | How long closed jobs stayed open (average and median), counting only jobs whose opening we saw |
