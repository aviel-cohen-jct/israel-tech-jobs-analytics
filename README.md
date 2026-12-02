# Israel Tech Jobs Analytics

**An end-to-end data platform that collects job postings from a range of Israeli tech companies, processes and classifies them, and provides insights through a Power BI dashboard and a REST API.**

<!-- Screenshot: the Overview page -->

## What the data shows

- **Just over half of the openings are in engineering and data.** The rest are business roles, led by product management. Even at tech companies, nearly every other opening is not a development job.
- **Almost a third of the openings ask for AI skills.** LLM is already the third most requested technology, right after AWS and Python.
- **We identified two main types of AI roles.** Data scientists, who develop and train models, and AI engineers, who build products on top of language models. **AI engineering already has its own toolkit:** every one of its postings mentions LLM, and most also mention LangChain and RAG.
- **Just over half of the companies mention hybrid work in their postings,** and those companies account for just over half of the openings.

<!-- Screenshot: the Technologies page -->

## How it works

```mermaid
flowchart LR
    A["35 companies<br/>Greenhouse · Ashby · Lever"] -->|"collect<br/>twice a day"| B
    subgraph DB["PostgreSQL (Neon)"]
        B[(Raw)] -->|transform| C[(Clean)] -->|SQL views| D[(Analytics)]
    end
    D --> E[Power BI dashboard]
    D --> F[REST API]
```

| Stage | What happens |
|---|---|
| **Collection** | **Twice a day, automatically in the cloud,** using the public APIs of the applicant tracking systems Greenhouse, Ashby and Lever |
| **Raw** | **Every response is stored exactly as received.** Everything else can be rebuilt from it |
| **Clean** | **One row per job:** role, seniority, city and technologies. **Tracked over time:** when each job opened, and when it closed |
| **Analytics** | **The layer the dashboard and the API read from.** A star schema: a jobs fact table, with dimension tables for companies, technologies and dates |

## How it's built

- **Classification rules live in configuration files.** Changing a rule reclassifies the entire history automatically, back to the first day of collection.
- **Testing:** 321 tests, 98% test coverage, and every classification rule is tested against real job titles.
- **Security:** the dashboard connects with a read-only database user. Credentials and server addresses are never committed to the repository, and a test fails if one slips in.
- **Integrity:** data is collected only from sources the companies publish for public use.

## Tools

Python, PostgreSQL, SQLAlchemy, Alembic, FastAPI, Power BI, Docker, GitHub Actions, Neon, pytest.

## Running it

All you need is Docker:

```
cp .env.example .env
docker compose up -d
docker compose run --rm app jobmarket collect
docker compose run --rm app jobmarket transform
```

Then open `http://127.0.0.1:8000/docs`.

## About the data

**The dataset covers 35 Israeli tech companies** that publish their job openings through applicant tracking systems with public APIs. **Data collection began on November 9, 2026.** Since then, every version of every posting has been stored, so changes in the market can be followed over time.

## Decisions along the way

- **Hybrid work is measured per company, not per job.** Companies mention it in only some of their postings. One company states that all of its offices are hybrid, yet the word appears in only a third of its postings.
- **"Opened this week" counts only jobs we saw appear.** A job that already existed when we started following a company is not counted as new.
- **We split AI jobs into two roles after reviewing every title.** The word "AI" now appears in titles from every field, and on its own it no longer says anything.

## Further reading

- **[Data dictionary](docs/data-dictionary.md):** a description of every table and column in the reporting layer.
- **[Project log (in Hebrew)](docs/progress-log.he.md):** a chronological record of every step, decision and mistake.
- **[Requirements and design decisions (in Hebrew)](docs/SRS.md):** the specification written before the first line of code, and every design decision with its reasoning.
