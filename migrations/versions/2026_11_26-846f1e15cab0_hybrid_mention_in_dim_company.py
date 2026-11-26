"""hybrid mention in dim_company

One yes/no column on every company: mentions_hybrid. True when at least one of its open jobs
mentions hybrid work in its description.

Why per company and not per job: companies paste one fixed sentence into their postings
("All our offices work in a hybrid model", "#LI-Hybrid"), but not always into all of them.
One company states that all its offices are hybrid, yet only 6 of its 20 postings say so. A
job without the word is therefore not "on-site", only "not mentioned"; the company is the
unit we can answer for.

The rule: the word "hybrid", but not when it describes technology rather than the workplace.
Checked by hand on 2026-11-26 against every company with only a few mentions; the false hits
were "hybrid-cloud infrastructure", "vector/hybrid retrieval" and "hybrid and usage-based
pricing models". A new false use will be counted until it is added here.

CREATE OR REPLACE keeps the view and the powerbi_reader privileges; the new column is added
at the end, which Postgres allows.

Revision ID: 846f1e15cab0
Revises: 10178931ff8f
Create Date: 2026-11-26

"""
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '846f1e15cab0'
down_revision: str | Sequence[str] | None = '10178931ff8f'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# ~* : regular expression, ignoring upper/lower case.
# \m ... \M : "hybrid" as a whole word (also inside "#LI-Hybrid").
# (?! ...) : but not when followed by cloud / retrieval / "and usage" (spaces, "-" or "/"
# in between are allowed).
HYBRID_RULE = r"\mhybrid\M(?![\s/-]*(cloud|retrieval|and usage))"

DIM_COMPANY = f"""
CREATE OR REPLACE VIEW analytics.dim_company AS
SELECT
    c.company_id,
    c.name AS company,
    c.source,
    EXISTS (
        SELECT 1
        FROM clean.jobs j
        WHERE j.company_id = c.company_id
          AND j.is_active
          AND j.description_text ~* '{HYBRID_RULE}'
    ) AS mentions_hybrid
FROM clean.companies c
"""

PREVIOUS_DIM_COMPANY = """
CREATE VIEW analytics.dim_company AS
SELECT company_id, name AS company, source
FROM clean.companies
"""


def upgrade() -> None:
    op.execute(DIM_COMPANY)


def downgrade() -> None:
    # A view cannot lose a column with CREATE OR REPLACE, so drop it and create the old one.
    # This drops the powerbi_reader privilege on it (see README to grant it again).
    op.execute("DROP VIEW analytics.dim_company")
    op.execute(PREVIOUS_DIM_COMPANY)
