"""hybrid mention: allow list instead of exceptions

The previous rule counted every "hybrid" except known technical uses. Every check found a new
one ("usage-based or hybrid pricing", "SaaS and hybrid offerings", "hybrid and multi-cloud
patterns"), and each one wrongly counts a company: the card would then claim something false.

The new rule counts only wordings that describe the workplace, all taken from real postings
(2026-11-26). A new wording is missed until it is added here: the company then shows as "not
mentioned", which is what the card already says about companies we cannot tell. Missing one
keeps "at least N companies mention hybrid work" true; a wrong count does not.

Same column, same view: CREATE OR REPLACE keeps the powerbi_reader privileges.

Revision ID: 3c8816540df0
Revises: 846f1e15cab0
Create Date: 2026-11-26

"""
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '3c8816540df0'
down_revision: str | Sequence[str] | None = '846f1e15cab0'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Postgres regular expressions, matched with ~* (ignoring upper/lower case).
# \m and \M: start and end of a word. \s: a space or a new line. \w: a letter or digit.
WORKPLACE_WORDINGS = [
    r"#(li|il)-hybrid\M",  # the LinkedIn tag recruiters add: "#LI-Hybrid"
    r"\mhybrid[\s-]+(work|working|position|role|company)\M",  # "hybrid work model", "Hybrid position"
    r"\mhybrid\s+\w+\s+(role|position)\M",  # "Hybrid student role"
    r"\min a hybrid (work )?model\M",  # "All our offices work in a hybrid model"
    r"\ma hybrid of remote\M",  # "a hybrid of remote and in-office work"
    r"model:\s*hybrid\M",  # "Work model: Hybrid"
    r"(^|[.\n])[ \t]*hybrid[ \t]*\.?[ \t]*(\n|$)",  # "Hybrid" alone on its line: "Glilot\nHybrid\n"
]
HYBRID_RULE = "|".join(f"({w})" for w in WORKPLACE_WORDINGS)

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


def upgrade() -> None:
    op.execute(DIM_COMPANY)


def downgrade() -> None:
    # Back to the exceptions rule; same columns, so CREATE OR REPLACE is enough.
    previous_rule = r"\mhybrid\M(?![\s/-]*(cloud|retrieval|and usage))"
    op.execute(DIM_COMPANY.replace(HYBRID_RULE, previous_rule))
