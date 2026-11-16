<div dir="rtl">

# Israel Tech Jobs Analytics

מערכת End-to-End שאוספת משרות הייטק בישראל ממערכות גיוס (ATS), מעבדת אותן, שומרת אותן ב-PostgreSQL ומציגה תובנות דרך API ו-Dashboard.

האפיון המלא נמצא ב-[docs/SRS.md](docs/SRS.md).

---

## 📍 איפה אנחנו עכשיו

| | |
|---|---|
| **שלב נוכחי** | שלב 3: עיבוד ושכבה נקייה. 3א ✅, 3ב ✅, 3ג ✅. **שלב 3 הושלם ואומת בענן** |
| **מה עובד** | **איסוף יומי אוטומטי בענן:** GitHub Actions אוסף פעמיים ביום, ב-04:17 וב-16:17 UTC, מ-33 חברות (Greenhouse ו-Ashby), כ-1,300 משרות, ושומר ב-Neon. בדיקות אוטומטיות רצות בכל העלאה. 156 בדיקות עוברות. **חדש:** `jobmarket transform` בונה את השכבה הנקייה, `clean`, ורץ בענן מיד אחרי האיסוף |
| **לבדוק** | שהריצות המתוזמנות רצות, פעמיים ביום. GitHub מאחר באופן קבוע: ה-04:17 רץ בפועל בסביבות 12:00 UTC, וה-16:17 בסביבות 21:30. זה תקין |
| **הצעד הבא** | לוודא בענן ש-Ashby עובדת. אחר כך 4ג: מחבר ל-Lever |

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

# 4. Create / update the database tables (Alembic migrations)
uv run alembic upgrade head

# 5. Run all tests (integration tests use a separate "<db>_test" database)
uv run pytest

# 6. Lint (code quality check)
uv run ruff check .

# 7. Collect jobs from all companies into the local DB
uv run jobmarket collect

# 8. Build / update the clean layer from the raw layer
uv run jobmarket transform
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
| `uv run jobmarket collect --only wizinc` | אוספת רק מחברה אחת, לפי המזהה שלה |
| `uv run jobmarket transform --rebuild` | מוחקת את `clean` ובונה אותה מחדש מכל ההיסטוריה. אחרי שינוי בקבצי ה-YAML זה קורה **לבד** (D-16) |
| `uv run alembic current` | מציגה באיזו גרסת מבנה נמצא מסד הנתונים |
| `uv run alembic revision --autogenerate -m "..."` | יוצרת קובץ הגירה חדש אחרי שינוי במודלים |
| `docker exec -it jobmarket-db psql -U jobmarket` | פותחת שורת פקודה של SQL בתוך מסד הנתונים |

> **הערה:** ה-DB רץ על פורט **5433** ולא על פורט ברירת המחדל 5432, כי במחשב הפיתוח 5432 תפוס על ידי פרויקט אחר.

---

## 🗂️ מבנה הפרויקט (מה קיים כרגע)

<div dir="ltr">

```
israel-tech-jobs-analytics/ # (local folder is named data-intelligence-project)
├── src/jobmarket/          # The Python package (all application code lives here)
│   ├── config.py           #   Reads settings from .env
│   ├── companies.py        #   Loads + validates config/companies.yaml
│   ├── connectors/         #   One connector per ATS
│   │   ├── base.py         #     Common interface all connectors implement
│   │   ├── http.py         #     Shared base for JSON APIs: request, retries, errors
│   │   ├── greenhouse.py   #     Greenhouse: URL + where the jobs are in the answer
│   │   └── ashby.py        #     Ashby: same, and skips unlisted jobs
│   ├── ingestion.py        #   The collector: fetch every company -> raw layer
│   ├── transform.py        #   The ETL: raw layer -> clean layer (lifecycle, rebuild)
│   ├── processing/         #   Cleaning helpers used by the ETL
│   │   ├── parsers.py      #     Raw payload -> JobRecord (one function per source)
│   │   ├── locations.py    #     Recognizing Israeli cities in location text
│   │   ├── roles.py        #     Title -> role category, seniority, employment type
│   │   ├── technologies.py #     Finding named technologies in title + description
│   │   └── text.py         #     Whitespace, HTML -> plain text, keyword matching
│   ├── cli.py              #   Command line: `jobmarket collect`, `jobmarket transform`
│   └── db/
│       ├── engine.py       #     Database connection
│       └── models.py       #     Table definitions (raw + clean layers)
├── migrations/             # Alembic: versioned changes to the DB structure
│   └── versions/           #   One file per change, applied in order
├── tests/
│   ├── unit/               # Fast tests, no DB or network
│   ├── integration/        # Tests against a real PostgreSQL (separate test DB)
│   └── fixtures/           # Saved real API responses used by tests
├── config/
│   ├── companies.yaml      # Companies to collect from (verified)
│   ├── locations.yaml      # Israeli cities, regions and their spellings
│   ├── roles.yaml          # Rules for classifying jobs by title
│   └── technologies.yaml   # Technologies, their families and spellings
├── docs/
│   └── SRS.md              # Requirements spec
├── alembic.ini             # Alembic settings (no DB password here)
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
- **הגירה (migration)**: קובץ שמתאר שינוי אחד במבנה מסד הנתונים, למשל "צור טבלה". הקבצים ממוספרים ומוחלים לפי הסדר, וככה אותו מבנה נוצר בדיוק אותו דבר אצלי, בבדיקות ובענן. הכלי שמנהל אותם הוא `alembic`.
- **מחבר (connector)**: קוד שיודע לדבר עם מערכת גיוס אחת. לכל המחברים יש אותו ממשק, ולכן הוספת מערכת חדשה לא דורשת שינוי בשאר הקוד.
- **hash**: "טביעת אצבע" של תוכן. כל שינוי, אפילו של תו אחד, יוצר טביעה אחרת. בעזרתו יודעים אם משרה השתנתה, בלי להשוות את כל הטקסט.

### השכבה הגולמית (`raw`)

| טבלה | שורה אחת = | מה יש בה |
|---|---|---|
| `raw.ingestion_runs` | ריצת איסוף אחת | מתי, סטטוס (הצליחה, חלקית, נכשלה), סביבה, גודל מסד הנתונים, סיכום |
| `raw.source_fetches` | משיכה מחברה אחת בריצה אחת | הצליחה או לא, קוד תשובה, כמה משרות, **רשימת המזהים של כל המשרות שנראו**, שגיאה |
| `raw.job_payloads` | גרסה אחת של משרה | התוכן המלא כ-JSON. נשמרת **רק כשמשרה חדשה או השתנתה** |

השכבה מזהה חברה לפי טקסט (`greenhouse` ו-`wizinc`), ולא לפי קישור לטבלה אחרת. ככה היא נשארת פשוטה ועצמאית.

### השכבה הנקייה (`clean`)

נבנית **רק** מהשכבה הגולמית, על ידי `jobmarket transform`. אפשר למחוק ולבנות אותה מחדש בכל רגע (D-14).

| טבלה | שורה אחת = | מה יש בה |
|---|---|---|
| `clean.jobs` | **משרה אחת** בישראל, לא גרסה | כותרת, עיר, מחלקה, תיאור בלי HTML, קישור, תאריך פרסום. **סיווג:** `role_category`, `is_tech`, `seniority`, `employment_type`. **מחזור חיים:** `first_seen_at`, `last_seen_at`, `closed_at`, `is_active` |
| `clean.companies` | חברה | מקור, מזהה, שם לתצוגה |
| `clean.locations` | עיר בישראל | שם קנוני ואזור, מתוך `config/locations.yaml` |
| `clean.technologies` | טכנולוגיה | שם ומשפחה (`category`), מתוך `config/technologies.yaml` |
| `clean.job_technologies` | **זוג** של משרה וטכנולוגיה | טבלת קישור: משרה עם 7 טכנולוגיות = 7 שורות. כך משרה יכולה להזכיר הרבה טכנולוגיות, וטכנולוגיה מוזכרת בהרבה משרות |
| `clean.etl_state` | שורה אחת בלבד | מספר ריצת האיסוף האחרונה שעובדה |

**שני כללים שמאפשרים שחזור:** כל זמן נלקח מריצת האיסוף (`started_at`), אף פעם לא מהשעון. והריצות מעובדות אחת אחרי השנייה, לפי הסדר.

**שאילתה לדוגמה, משרות פתוחות לפי חברה:**

<div dir="ltr">

```sql
SELECT c.name, count(*) AS open_jobs
FROM clean.jobs j JOIN clean.companies c USING (company_id)
WHERE j.is_active
GROUP BY c.name ORDER BY open_jobs DESC;
```

</div>

---

## 📓 יומן התקדמות

### 2026-11-08: תכנון ושלב 1

**תכנון**
- נכתב מסמך אפיון v2.0 ([docs/SRS.md](docs/SRS.md)), על בסיס האפיון המקורי והערות שנאספו.
- **החלטות מרכזיות:**
  - מקור הנתונים הוא ה-API הציבורי של מערכות גיוס: Greenhouse, אחריו Comeet ואחריו Lever. אין scraping. *(Comeet הוסרה ב-2026-11-16, ראו D-18)*
  - מודל snapshots: לכל משרה נשמרים first_seen, last_seen ו-closed. האיסוף יומי.
  - שכר לא נכלל בגרסה 1.
  - כלי הפרויקט: uv ו-Python 3.13.
  - ה-repo ב-GitHub פרטי עד סוף הפרויקט.

**שלב 1: Setup**
- נוצר Git repo מקומי.
- נבנה שלד הפרויקט: `pyproject.toml`, חבילת `src/jobmarket`, תיקיית בדיקות.
- הותקנו הספריות: httpx, SQLAlchemy, psycopg, Pydantic, pydantic-settings ו-PyYAML. לפיתוח: pytest ו-ruff.
- PostgreSQL 16 רץ ב-Docker Compose על פורט 5433. (עודכן מאוחר יותר ל-18, ראו 2026-11-09.)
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

### 2026-11-09: סגירת Q-01, איפה רץ האיסוף היומי

**ההחלטה:** שתי סביבות נפרדות (D-10 באפיון).

| | פיתוח | ייצור |
|---|---|---|
| איפה | המחשב שלי | ענן |
| מסד נתונים | PostgreSQL ב-Docker | Neon (חינמי) |
| מי מריץ | אני, ידנית | GitHub Actions, פעם ביום |
| נתונים | ניסיון | ההיסטוריה האמיתית |

**למה:**
- אם האיסוף רץ על המחשב האישי, כל יום שהמחשב כבוי הוא חור בנתונים.
- שרת חיצוני לא יכול לכתוב למחשב ביתי, ולכן צריך מסד נתונים בענן.
- ההפרדה מגינה על הנתונים האמיתיים מפני באגים בזמן פיתוח.

**החלטות נלוות:**
- **D-12, חיסכון בנפח:** התוכן של משרה נשמר רק כשהיא חדשה או השתנתה. למה: מגבלת הנפח של Neon בחינם היא 1GB. בלי החיסכון היא הייתה מתמלאת תוך כמה חודשים.
- **D-13, מעקב נפח:** אזהרה כשמסד הנתונים עובר 80% מהמגבלה.
- **שלב 2 הורחב:** הוא ייגמר כשהאיסוף הגולמי כבר רץ בענן כל יום, כדי שההיסטוריה תתחיל להצטבר מוקדם. את ה-ETL נריץ עליה בדיעבד.

**מושגים:**
- **סביבת פיתוח מול סביבת ייצור:** בפיתוח כותבים ובודקים, ומותר לשבור. בייצור רצה המערכת "האמיתית", ולא נוגעים בה ידנית.
- **GitHub Actions:** שירות של GitHub שמריץ קוד על שרתים שלו. אצלנו הוא יריץ את הבדיקות בכל העלאה, ואת האיסוף פעם ביום.
- **GitHub Secret:** מקום מוצפן ב-GitHub לשמירת סיסמאות, כמו קובץ `.env`, אבל בענן.

### 2026-11-09: שלב 2, חצי א': איסוף מקומי

**מה נבנה:**
1. **ספריות חדשות:** `alembic` (הגירות), `tenacity` (ניסיון חוזר), `respx` (מדמה תשובות HTTP בבדיקות).
2. **שלוש טבלאות גולמיות** (ראו "השכבה הגולמית" למעלה), שנוצרות על ידי הגירה ראשונה.
3. **קריאת רשימת החברות** עם בדיקות תקינות: חסר מזהה, מערכת לא מוכרת, חברה כפולה.
4. **מחבר ל-Greenhouse:**
   - ניסיון חוזר עד 3 פעמים, עם המתנה הולכת וגדלה, כשהשרת לא זמין (שגיאות 5xx, 429, timeout).
   - שגיאות קבועות כמו 404 לא מנוסות שוב.
5. **מנגנון האיסוף:**
   - עובר על כל החברות, עם השהיה של שנייה ביניהן.
   - כל חברה נשמרת בטרנזקציה נפרדת, וחברה שנכשלה לא עוצרת את הריצה.
   - בסוף הריצה נרשמים הסטטוס וגודל מסד הנתונים.
6. **פקודה:** `uv run jobmarket collect`.
7. **בדיקות:** 23 בדיקות, כולן עוברות. בדיקות האינטגרציה רצות על מסד נתונים נפרד (`jobmarket_test`), כדי לא לגעת בנתוני הפיתוח.

**החלטה:** השכבה הגולמית מזהה חברה לפי טקסט, בלי קישור לטבלת חברות. למה: היא "רשת הביטחון", ולכן צריכה להיות פשוטה ועצמאית.

**תוצאות ההרצה האמיתית הראשונה:**

| ריצה | חברות | משרות שנראו | גרסאות חדשות שנשמרו |
|---|---|---|---|
| 1 | 18/18 הצליחו | 1,017 | 1,017 |
| 2 (חצי שעה אחרי) | 18/18 הצליחו | 1,017 | **0** |

- **החיסכון עובד:** בריצה השנייה שום דבר לא נשמר פעמיים.
- **נפח:** 1,017 משרות תופסות כ-5MB. מסד נתונים ריק תופס בערך 8MB בפני עצמו.
- **הערכה:** אם כ-3% מהמשרות משתנות או נוספות ביום, זה בערך 100MB בשנה, הרבה מתחת למגבלה של 1GB.

### 2026-11-09: שלב 2, חצי ב': איסוף יומי בענן ✅

**מה נבנה:**
- **`.github/workflows/ci.yml`:** בדיקות אוטומטיות בכל העלאה ל-GitHub. כולל בדיקת איכות קוד, יצירת טבלאות ו-28 בדיקות, על מסד נתונים זמני.
- **`.github/workflows/collect.yml`:** איסוף פעמיים ביום, ב-04:17 וב-16:17 UTC, וגם בלחיצת כפתור. (במקור: 05:00 UTC. שונה ב-2026-11-10, ראו למטה.) יוצר או מעדכן את הטבלאות ב-Neon, ואז מריץ `jobmarket collect`.
- **המרת כתובת אוטומטית:** הקוד מקבל את כתובת החיבור כמו ש-Neon נותן אותה (`postgresql://...`).

**חשבון Neon:**
- נפתח פרויקט ב-Neon, עם ענף `production`.
- כתובת החיבור נשמרת **רק** כ-GitHub Secret בשם `DATABASE_URL`. היא לא נמצאת בקוד, לא בקבצים ולא במחשב המקומי.
- נבחר **חיבור ישיר**, בלי Connection pooling, כי אצלנו יש חיבור אחד ביום.

**החלטה: PostgreSQL 18 בכל הסביבות.**
- הפרויקט ב-Neon נוצר על גרסה 18, ואצלנו היה 16. כדי שהפיתוח יהיה זהה לייצור, עדכנו את Docker ואת ה-CI ל-18.
- מסד הנתונים המקומי נמחק ונבנה מחדש. נמחקו רק נתוני ניסיון, ונאספו מחדש מיד (1,020 משרות).
- **פרט טכני:** בגרסה 18, תמונת Docker של PostgreSQL שומרת נתונים בנתיב אחר. לכן הכונן מחובר עכשיו ל-`/var/lib/postgresql`, ולא ל-`/var/lib/postgresql/data`.

**מושגים:**
- **CI (Continuous Integration):** בדיקה אוטומטית של כל שינוי בקוד, ברגע שהוא מועלה.
- **Workflow:** קובץ שמתאר ל-GitHub Actions מה להריץ ומתי.
- **Cron:** תחביר לתזמון. `0 5 * * *` פירושו "כל יום, בדקה 0 של שעה 5".

**ההרצה הראשונה בענן (ידנית, דרך Run workflow):**

| run_id | status | environment | jobs_seen | new_payloads | db_size |
|---|---|---|---|---|---|
| 1 | success | production | 1020 | 1020 | 13 MB |

- הריצה לקחה 52 שניות. האימות נעשה עם שאילתה ב-SQL Editor של Neon.
- **תיקון אחרי ההרצה:** GitHub הזהיר שהרכיבים `actions/checkout` ו-`setup-uv` בנויים על Node.js 20, שיוצא משימוש. עודכנו ל-`checkout@v5` ול-`setup-uv@v7`.

**איך מריצים איסוף ידני בענן:** ב-GitHub, לשונית **Actions** ← **Daily collection** ← **Run workflow** ← **Run workflow**.

**איך בודקים את הנתונים בענן:** ב-Neon, **SQL Editor**, ומריצים למשל:

<div dir="ltr">

```sql
SELECT run_id, status, environment, stats->>'jobs_seen' AS jobs_seen,
       stats->>'new_payloads' AS new_payloads, pg_size_pretty(db_size_bytes) AS db_size
FROM raw.ingestion_runs ORDER BY run_id DESC;
```

</div>

### 2026-11-10: הריצה המתוזמנת הראשונה לא רצה, ותזמון חדש

**מה קרה:** הריצה שתוזמנה ל-05:00 UTC לא התחילה בכלל. ההגדרה הייתה תקינה, אבל GitHub לא מבטיח ריצות מתוזמנות: בעומס הוא מדלג עליהן, בעיקר בשעות עגולות, כי שם מתוזמן הכי הרבה בעולם.

**מה עשינו:**
- **הרצה ידנית,** כדי שלא יהיה חור בנתונים: 1,029 משרות שנראו, ו-32 גרסאות חדשות שנשמרו.
- **תזמון חדש:** פעמיים ביום, בדקות לא עגולות: **04:17** ו-**16:17** UTC. הריצה השנייה היא גיבוי. בזכות החיסכון בנפח (D-12) היא כמעט לא צורכת מקום.
- **לעתיד (שלב 8):** התראה אוטומטית אם עברו יותר מ-24 שעות בלי ריצה מוצלחת.

**לקח:** בשירותי תזמון משותפים, לא בוחרים דקה 0, ולא סומכים על ריצה בודדת.

### 2026-11-10: ניתוח ראשון של הנתונים, ותכנון שלב 3

**ניתוח בין שתי הריצות הראשונות בייצור** (שיעור SQL: `WITH`, `unnest`, `EXCEPT`, `JOIN`):

| | מספר |
|---|---|
| נפתחו | 19 |
| נסגרו | 10 |
| שונו | 13 (32 גרסאות חדשות, פחות 19 משרות חדשות) |
| בדיקה | 1,020 + 19 − 10 = 1,029 ✔ |

**ממצאים לקראת שלב 3:**
- רק כ-26% מהמשרות שנאספות נמצאות בישראל, כ-268 מתוך 1,020. השאר בחו"ל.
- שמות המיקומים מבולגנים: `Tel Aviv`, `Tel Aviv, Israel`, `Tel Aviv District, Israel` ועוד.
- שמות המחלקות לא אחידים ומערבבים תפקידים, ולכן הסיווג יהיה לפי הכותרת.

**החלטות (SRS v2.3):**
- **D-14, שחזור:** ה-ETL מעבד ריצה אחרי ריצה, לוקח את הזמן מהריצה ולא מהשעון, וזוכר איפה עצר. `transform --rebuild` בונה את `clean` מחדש מכל ההיסטוריה.
- **D-15:** ב-`clean` רק משרות בישראל, מכל סוגי התפקידים, עם `role_category` ו-`is_tech`.
- **חלוקה:** 3א בסיס ומחזור חיים, 3ב סיווג תפקידים, 3ג טכנולוגיות.

### 2026-11-11: שלב 3א, השכבה הנקייה ✅

**התזמון בענן:** הריצה של 16:17 UTC אתמול רצה בפועל רק ב-21:49 UTC, באיחור של 5.5 שעות. זה עיכוב של GitHub ולא בעיית שעון. עיכובים לא פוגעים בנתונים, כי הזמן של כל ריצה נשמר. ממשיכים לעקוב.

**מה נבנה:**
- **ארבע טבלאות בסכמה `clean`**, בהגירה חדשה. בנוסף, אינדקס על `raw.job_payloads.fetch_id`, כי ה-ETL קורא לפיו.
- **`config/locations.yaml`:** 24 ערים בישראל, עם אזור וכל צורות הכתיב, כולל עברית.
- **`processing/`:** פענוח משרה של Greenhouse לרשומה אחידה, ניקוי HTML וזיהוי ערים.
- **`transform.py`:** עיבוד ריצה אחרי ריצה. משרה חדשה נוצרת, משרה שנראתה שוב מתעדכנת, משרה שנעלמה נסגרת, ומשרה שחזרה נפתחת מחדש. חברה שהמשיכה ממנה נכשלה לא נוגעים בה (D-04).
- **`jobmarket transform`** ו-`--rebuild`, ושלב חדש ב-`collect.yml` אחרי האיסוף.
- **35 בדיקות חדשות,** ובסך הכול 63.

**תוצאות במחשב המקומי:**
- ריצה 1: 268 משרות בישראל. **לכולן זוהתה עיר:** 216 בתל אביב, 50 בהרצליה ו-2 ברמת גן.
- ריצה 2, יומיים אחרי: 12 נפתחו, 4 שונו ו-8 נסגרו.
- **בדיקת D-14 על נתונים אמיתיים:** שחזור מלא מול עיבוד יומי. 280 שורות בשניהם, ו-0 הבדלים.
- **בדיקה שהבדיקות עובדות:** הכנסנו בכוונה `now()` במקום זמן הריצה, ו-6 בדיקות נכשלו.

**אימות בענן:** הרצה ידנית של **Daily collection**. ה-ETL עיבד את כל 4 הריצות שנאספו ב-Neon, לפי הסדר: 284 משרות בישראל נראו מאז תחילת האיסוף, 273 פתוחות ו-11 נסגרו. `etl_state.last_run_id = 4`.

**מגבלה ידועה:** אם משרה משתנה מגרסה א' לב' ואז **חוזרת בדיוק** לא', השכבה הגולמית לא שומרת את א' שוב (D-12). לכן `clean` תמשיך להציג את ב' עד השינוי הבא. נדיר מאוד, ותועד בקוד.

### 2026-11-11: שלב 3ב, סיווג משרות לפי הכותרת ✅

**איך:** קובץ כללים חדש, `config/roles.yaml`. לכל סוג יש מילות מפתח. הכללים נבדקים **לפי הסדר**, והראשון שמתאים מנצח. השאלה שמאחורי הסדר: "מה האדם הזה עושה כל היום?". לכן `Product Manager - AI Security` הוא Product, ו-`Sales Engineer` הוא Sales. מילים כלליות כמו `Engineer` נבדקות אחרונות.

**החלטות (SRS v2.4):**
- **21 סוגי תפקידים.** `is_tech`: כן לפיתוח, נתונים, אבטחה, DevOps, QA ו-IT. לא ל-Product, Design ותפקידים עסקיים.
- **ותק:** Junior, Senior, Staff / Principal, Team Lead, Manager, Director+, ו-**Not specified**. לא ממציאים רמה שלא נכתבה. `Manager` לבדה היא לא רמה: ב-`Product Manager` היא שם התפקיד.
- **`employment_type`:** Full-time, Temporary (בעיקר החלפות חופשת לידה), Part-time. משרה זמנית היא לא תקן חדש.
- **`workplace_type` הוסר:** רק 2 מתוך 280 משרות ציינו אותו.
- **D-16, שחזור אוטומטי:** טביעת אצבע של קבצי הכללים נשמרת ב-`etl_state`. שינוי בכללים, ה-`transform` הבא משחזר הכול לבד, גם בענן.

**תהליך:** הרצנו את הכללים על כל 280 הכותרות האמיתיות לפני שחיברנו אותם. נמצאו ותוקנו 3 טעויות: `MacOS` סיווג חוקר אבטחה כ-Mobile, `CTO Office` סיווג מפתחים כ-Operations, ו-`Networking Group` סיווג מפתח כ-DevOps.

**תוצאות (משרות פתוחות, במחשב המקומי):**
- 161 משרות טכנולוגיה מתוך 280, כ-58%. הסוגים הגדולים: Product (40), Security (35), Software Engineering (30).
- **ותק:** כמחצית מהמשרות לא מציינות ותק. מבין אלה שכן, Senior הוא הנפוץ ביותר.
- **11 משרות זמניות,** כ-4%.
- רק משרה אחת לא סווגה: `General Application (Israel)`, שהיא לא משרה אמיתית.
- **40 בדיקות חדשות,** ובסך הכול 103. כל מקרה בבדיקות מתעד החלטה בטקסונומיה.

**אימות בענן:** הרצה ידנית. המיגרציה הוסיפה את העמודות, וה-`transform` זיהה שהכללים השתנו ושחזר הכול לבד (D-16). ב-Neon: 273 משרות פתוחות, כולן מסווגות, 159 מהן טכנולוגיות (58%). רק אחת ב-`Other`.


### 2026-11-16: שלב 3ג, טכנולוגיות ✅

**בדיקת האיסוף אחרי כמה ימים בלי לגעת בפרויקט:** 15 ריצות, כולן הצליחו, שתיים בכל יום ובלי חורים. GitHub מאחר באופן קבוע, 5 עד 8 שעות. זה לא פוגע בנתונים, כי הזמן האמיתי של כל ריצה נשמר.

**מחקר לפני הקוד:** חיפשנו כ-150 טכנולוגיות בכל התיאורים, ובדקנו את ההקשר של המילים החשודות:
- `R` הופיע ב-95 משרות, ו**כולן** היו `R&D`.
- `go` הופיע ב-133, כולל `go to` ו-`Go To Market`.
- `excel` ו-`express` הופיעו גם כפעלים: `You will excel`, `to express their personality`.
- `AI` הופיע ב-229 משרות, בעיקר במשפטים שיווקיים כמו `for the AI era`.

**החלטות (D-17):** רק טכנולוגיות עם שם. רק כתיב חד-משמעי: מילים דו-משמעיות לפי אותיות גדולות, וביטויים כמו `R&D` נמחקים לפני החיפוש. `R` יצא. כל אזכור נספר. 12 משפחות, כולל Security Tools החדשה.

**מה נבנה:**
- **`config/technologies.yaml`:** כ-190 טכנולוגיות, עם משפחה וכינויים.
- **`processing/technologies.py`:** חיפוש בטקסט. שמות ארוכים נמצאים קודם ו"נאכלים", כך ש-`Claude Code` לא נספר גם כ-`Claude`, ו-`Spring Boot` לא גם כ-`Spring`.
- **שתי טבלאות:** `clean.technologies` ו-`clean.job_technologies`, טבלת קישור רבים-לרבים.
- **28 בדיקות חדשות,** ובסך הכול 131. רובן משפטים אמיתיים מהתיאורים.

**בדיקה על הנתונים האמיתיים, ותיקונים:** `Oracle` תפס גם את `Oracle HCM`, מערכת משאבי אנוש, ולכן נוספה כטכנולוגיה נפרדת. נוספו `Codex`, `VertexAI`, `CloudFormation`, `Firebolt` ו-`Play Framework`.

**תוצאות (במחשב המקומי):** ב-228 מתוך 280 משרות נמצאה לפחות טכנולוגיה אחת. במשרת טכנולוגיה מוזכרות בממוצע 7. במשפחת Cloud: AWS 89, GCP 53, Azure 49. כלי קוד מבוססי AI כבר מופיעים בדרישות: `Claude Code` ב-20 משרות ו-`Cursor` ב-17.

**אימות בענן:** הרצה ידנית, שחזור אוטומטי (D-16). ב-Neon, משרות פתוחות במשפחת Cloud: AWS 83, Azure 48, GCP 48.


### 2026-11-16: שלב 4, מחקר מקורות. Comeet הוסרה (D-18)

**Comeet:** ה-API שלה דורש `token` שמנהל המערכת של החברה מקבל בהגדרות. ה-`token` אמנם מופיע בקוד של דף הקריירה הציבורי, אבל זה לא הופך אותו למורשה לשימוש שלנו. **החלטנו לא להשתמש בו.** בנוסף, monday כבר לא מפרסמת משרות ב-Comeet. גם האפיון המקורי (גרסה 2.0) כתב בטעות שה-`token` "נשלף מדף הקריירה". תוקן.

**במקום Comeet:** Ashby ו-Lever. לשתיהן יש API ציבורי ומתועד ללוח המשרות, בלי מפתח, בדיוק כמו Greenhouse.

**סריקה של כ-110 שמות של חברות ישראליות, וחיפוש ברשת:**

| מקור | חברות עם משרות בישראל | משרות בישראל |
|---|---|---|
| Greenhouse, חברות חדשות | 9 (Connecteam, Unframe, Mixtiles, Apiiro, Neo Security...) | ~51 |
| Ashby | 6 (Lemonade, Moon Active, Semperis, HoneyBook, Finout, Redis) | ~53 |
| Lever | 2 (WalkMe, Cloudinary) | ~13 |

**תובנות:**
- הרבה חברות ישראליות מפרסמות ב-Ashby או ב-Greenhouse **רק את המשרות בחו"ל**, ואת משרות הפיתוח בישראל במערכת אחרת.
- חברות גדולות כמו monday, Wix, Fiverr ו-HiBob לא נמצאות באף מקור ציבורי. זו מגבלה של הפרויקט, ונתעד אותה.


### 2026-11-16: שלב 4א, 9 חברות חדשות ב-Greenhouse ✅

**מה:** 9 שורות חדשות ב-`config/companies.yaml`: Connecteam, Unframe, Mixtiles, Apiiro, Neo Security, Duda, Salt Security, Island ו-Augury. **בלי שינוי בקוד:** `jobmarket collect` קורא את הקובץ בכל ריצה.

**בדיקה במחשב המקומי:** 51 משרות חדשות בישראל, בדיוק כמו במחקר. 50 בתל אביב, אחת בחיפה.

**פער שהתגלה בסיווג:** 8 מהכותרות החדשות לא התאימו לאף כלל, למשל `Search User Acquisition Manager`, `VP Data` ו-`Head of Supply Chain`. נוספו מילות מפתח ל-`roles.yaml`, והשחזור האוטומטי (D-16) סיווג מחדש את כל ההיסטוריה. נשארה ב-`Other` רק `General Application`, שהיא לא משרה אמיתית. לא נוספה המילה `growth` לבדה, כי אז `Growth Engineer` היה מסווג כ-Marketing.


### 2026-11-16: שלב 4ב, מחבר ל-Ashby ✅ (במחשב המקומי)

**מה זה Ashby:** מערכת גיוס אמריקאית מ-2018, פופולרית אצל סטארטאפים. ה-API של לוח המשרות ציבורי, בלי מפתח.

**מה נבנה:**
- **`connectors/http.py`, מחבר-בסיס משותף.** הניסיונות החוזרים וטיפול השגיאות עברו מהמחבר של Greenhouse לכאן, במקום להעתיק אותם. Greenhouse התקצר מ-80 שורות ל-25.
- **`connectors/ashby.py`:** הכתובת, איפה המשרות בתשובה, ו**דילוג על משרות עם `isListed = false`**. החברה לא פרסמה אותן ברבים, אז אנחנו לא אוספים אותן (D-18).
- **`parse_ashby`:** הופך משרה של Ashby ל-`JobRecord`. המיקום מורכב מהטקסט החופשי ומהכתובת המסודרת: `TLV` הופך ל-`TLV (Tel Aviv, Israel)`.
- **מיקומים משניים:** ב-Ashby, משרה יכולה להופיע בכמה ערים שבהן אפשר לעשות את אותה עבודה. אם **אחת** מהן בישראל, המשרה נחשבת ישראלית, והעיר שנשמרת היא הישראלית. היום אין אף משרה כזו, אבל הכלל מוכן.
- **6 חברות:** Lemonade, Moon Active, Semperis, HoneyBook, Finout ו-Redis. בקובץ החברות, ל-Ashby יש שדה `board` במקום `board_token`.
- **19 בדיקות חדשות,** ובסך הכול 156. כולל קובץ דוגמה עם 2 משרות אמיתיות, ובדיקת ETL שמערבבת Greenhouse ו-Ashby באותה ריצה.

**תוצאות במחשב המקומי:** 54 משרות חדשות בישראל. 5 כותרות חשפו פערים בסיווג, למשל `Product Economy Manager` של Moon Active ו-`Compliance Manager`, ונוספו מילות מפתח.

---

## ❓ החלטות פתוחות

| מזהה | שאלה | עד מתי |
|---|---|---|
| Q-05 | לוודא מה Neon עושה בפועל כשמגיעים למגבלת הנפח | כשנפתח את החשבון, בשלב 2 |

**החלטות שנסגרו:** Q-01, מקום האיסוף: בענן (D-10). Q-02, רשימת חברות ראשונית: 18 חברות. Q-03, סוגי תפקידים ורמות ותק: `config/roles.yaml` (D-15).

</div>
