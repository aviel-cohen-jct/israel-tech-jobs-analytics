<div dir="rtl">

# Israel Tech Jobs Analytics

מערכת End-to-End שאוספת משרות הייטק בישראל ממערכות גיוס (ATS), מעבדת אותן, שומרת אותן ב-PostgreSQL ומציגה תובנות דרך API ו-Dashboard.

האפיון המלא נמצא ב-[docs/SRS.md](docs/SRS.md).

---

## 📍 איפה אנחנו עכשיו

| | |
|---|---|
| **שלב נוכחי** | שלב 1: Setup ואימות מקורות ✅ הושלם |
| **מה עובד** | שלד הפרויקט, PostgreSQL ב-Docker, חיבור מהקוד ל-DB, 2 בדיקות עוברות, הקוד ב-GitHub (מאגר פרטי) |
| **הצעד הבא** | החלטה איפה ירוץ האיסוף היומי (Q-01) |
| **אחריו** | שלב 2: שכבת Raw ואיסוף מ-Greenhouse |

---

## 🚀 איך מרימים את הפרויקט

**דרישות:** Git, Docker Desktop (פועל), [uv](https://docs.astral.sh/uv/).

<div dir="ltr">

```bash
# 1. Install Python + all libraries (creates .venv automatically)
uv sync

# 2. Create your local settings file and set a real password in it
cp .env.example .env

# 3. Start PostgreSQL (port 5433)
docker compose up -d --wait

# 4. Run all tests
uv run pytest

# 5. Lint (code quality check)
uv run ruff check .
```

</div>

**פקודות שימושיות:**

| פקודה | מה היא עושה |
|---|---|
| `docker compose ps` | מציגה אם ה-DB רץ |
| `docker compose down` | עוצרת את ה-DB. הנתונים נשמרים |
| `docker compose down -v` | עוצרת את ה-DB **ומוחקת את כל הנתונים** |
| `uv run pytest tests/unit` | מריצה רק בדיקות יחידה, בלי צורך ב-DB |
| `uv add <ספרייה>` | מוסיפה ספרייה לפרויקט |

> **הערה:** ה-DB רץ על פורט **5433** ולא על פורט ברירת המחדל 5432, כי במחשב הפיתוח 5432 תפוס על ידי פרויקט אחר.

---

## 🗂️ מבנה הפרויקט (מה קיים כרגע)

<div dir="ltr">

```
israel-tech-jobs-analytics/ # (local folder is named data-intelligence-project)
├── src/jobmarket/          # The Python package (all application code lives here)
│   ├── config.py           #   Reads settings from .env
│   └── db.py               #   Creates the database connection
├── tests/
│   ├── unit/               # Fast tests, no DB or network
│   └── integration/        # Tests against a real PostgreSQL
├── config/
│   └── companies.yaml      # Companies to collect from (verified)
├── docs/
│   └── SRS.md              # Requirements spec
├── docker-compose.yml      # Runs PostgreSQL in a container
├── pyproject.toml          # Project definition + libraries
├── uv.lock                 # Exact locked library versions (managed by uv)
├── .env.example            # Settings template (no secrets)
├── .env                    # Real settings + password (NOT in git)
├── .gitignore              # Files git ignores
└── .gitattributes          # Forces LF line endings
```

</div>

**מושגים:**

- **`pyproject.toml`**: מגדיר את הפרויקט: שם, גרסת פייתון, הספריות שהוא צריך, והגדרות לכלים כמו pytest ו-ruff.
- **`uv.lock`**: הגרסאות **המדויקות** של כל הספריות. בזכותו כל מחשב מתקין בדיוק אותו דבר. לא עורכים אותו ידנית.
- **`.env` ו-`.env.example`**: `.env` מכיל את הסיסמאות האמיתיות ולא נכנס ל-Git. `.env.example` הוא תבנית עם אותם שמות הגדרות וערכים מדומים. גם Docker Compose וגם הקוד קוראים מ-`.env`, ולכן הם תמיד מסונכרנים.
- **בדיקת יחידה (unit)**: בודקת חלק קטן של קוד בבידוד, מהר, בלי DB ובלי רשת.
- **בדיקת אינטגרציה (integration)**: בודקת שכמה חלקים עובדים יחד, למשל הקוד שלנו מול DB אמיתי.

---

## 📓 יומן התקדמות

### 2026-11-08: תכנון ושלב 1

**תכנון**
- נכתב מסמך אפיון v2.0 ([docs/SRS.md](docs/SRS.md)), על בסיס האפיון המקורי והערות שנאספו.
- **החלטות מרכזיות:**
  - מקור הנתונים הוא ה-API הציבורי של מערכות גיוס: Greenhouse, אחריו Comeet ואחריו Lever. אין scraping.
  - מודל snapshots: לכל משרה נשמרים first_seen, last_seen ו-closed. האיסוף יומי.
  - שכר לא נכלל בגרסה 1.
  - כלי הפרויקט: uv ו-Python 3.13.
  - ה-repo ב-GitHub פרטי עד סוף הפרויקט.

**שלב 1: Setup**
- נוצר Git repo מקומי.
- נבנה שלד הפרויקט: `pyproject.toml`, חבילת `src/jobmarket`, תיקיית בדיקות.
- הותקנו הספריות: httpx, SQLAlchemy, psycopg, Pydantic, pydantic-settings ו-PyYAML. לפיתוח: pytest ו-ruff.
- PostgreSQL 16 רץ ב-Docker Compose על פורט 5433.
- שתי בדיקות עוברות:
  - `test_config`: ההגדרות נקראות נכון.
  - `test_db_connection`: הקוד מתחבר ל-PostgreSQL האמיתי ומקבל תשובה.
- **אימות מקור הנתונים:** נבדקו 54 חברות מועמדות ב-Greenhouse. ל-18 מהן יש משרות בישראל, כ-290 משרות בסך הכל. הרשימה נמצאת ב-[config/companies.yaml](config/companies.yaml).

**ממצאים מבדיקת ה-API:**
- Greenhouse מחזיר `first_published`, תאריך הפרסום האמיתי של המשרה. זה עוזר בחישוב משך הפתיחה.
- תיאורי המשרות מגיעים כ-HTML מקודד, וצריך לנקות אותם ב-ETL.
- חלק גדול מהמשרות אינן טכנולוגיות (Sales, Marketing וכו'). ההחלטה תתקבל בשלב 3.
- monday, Wix, Fiverr ו-HiBob לא נמצאו ב-Greenhouse, ולכן חשוב להוסיף את Comeet.

**Commits**
- `b8ea5a0`: Initial project setup
- `b0fe50e`: Normalize line endings to LF
- `0ab3f1a`: README עם תיעוד והתקדמות
- הקוד נדחף למאגר פרטי ב-GitHub.
- **שינוי שם:** המאגר נקרא עכשיו `aviel-cohen-jct/israel-tech-jobs-analytics`, כי השם הקודם היה כללי מדי. התיקייה במחשב נשארה `data-intelligence-project`, ושם חבילת הקוד נשאר `jobmarket`. ל-Docker Compose נקבע שם פרויקט קבוע, כדי שלא יהיה תלוי בשם התיקייה.

---

## ❓ החלטות פתוחות

| מזהה | שאלה | עד מתי |
|---|---|---|
| Q-01 | איפה ירוץ האיסוף היומי: מקומית, ב-GitHub Actions עם DB בענן, או ב-VPS | לפני שלב 2 |
| Q-02 | הרחבת רשימת החברות | שוטף |
| Q-03 | לשמור רק משרות טכנולוגיות, או את כולן עם סימון | שלב 3 |

</div>
