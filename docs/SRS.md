<div dir="rtl">

# Software Requirements Specification (SRS)

## Israel Tech Jobs Analytics

**מאגר:** `israel-tech-jobs-analytics` · **חבילת קוד:** `jobmarket`

| | |
|---|---|
| **גרסה** | 2.0 |
| **תאריך** | 2026-11-08 |
| **סטטוס** | טיוטה לאישור |
| **סוג הפרויקט** | End-to-End Data Engineering & Analytics Platform (פרויקט פורטפוליו) |
| **שפה עיקרית** | Python |
| **הערכת זמן** | 50–70 שעות, בתנאי שמקפידים על ה-scope |

**היסטוריית גרסאות**

| גרסה | שינוי |
|---|---|
| 1.0 | אפיון ראשוני |
| 2.0 | נסגרו מקור הנתונים ומודל ה-snapshots. שכר הוסר מגרסה 1. נוספו נרמול עברית ואנגלית, Alembic ותזמון. מבנה התיקיות פושט. |

---

## 1. סקירה

### 1.1 מטרת המערכת

מערכת End-to-End שאוספת, מעבדת, שומרת ומנתחת נתונים על משרות פתוחות בהייטק הישראלי. את התוצאות היא מציגה דרך REST API ו-Dashboard ב-Power BI.

המערכת מדגימה יכולות ב-Software Engineering, Data Engineering, Database Design, API Development, Data Analytics, Automation ו-Testing.

### 1.2 הבעיה העסקית

המידע על שוק העבודה בהייטק מפוזר. המערכת נותנת תמונה מבוססת נתונים על:

- הביקוש לתפקידים שונים.
- הטכנולוגיות המבוקשות ביותר.
- התפלגות המשרות לפי אזורים בישראל.
- מגמות בביקוש לאורך זמן.
- **כמה זמן משרה נשארת פתוחה**, לפי תפקיד, טכנולוגיה וחברה.
- הדרישות המקצועיות שמופיעות במודעות.

### 1.3 קהל יעד

מועמדים, אנליסטים, אנשי HR, מנהלי צוותי פיתוח, וכל מי שרוצה לחקור את שוק העבודה.

### 1.4 מגבלת הנתונים (חשוב)

הנתונים הם **מדגם** של השוק ולא השוק כולו. הם מייצגים חברות הייטק, בעיקר בינוניות וגדולות, שמפרסמות משרות דרך מערכות ה-ATS שנבחרו (סעיף 3). המגבלה הזו תופיע במפורש ב-README וב-Dashboard.

---

## 2. החלטות מרכזיות

| מזהה | החלטה | נימוק |
|---|---|---|
| D-01 | מקור הנתונים: ה-API הציבורי של לוחות המשרות ב-ATS (Greenhouse, אחריו Comeet, אחריו Lever), לרשימה מוגדרת של חברות ישראליות. | חוקי, יציב, מחזיר JSON מובנה. כל ATS הוא connector נפרד, וזה מאפשר להוסיף מקורות בעתיד. |
| D-02 | לא עושים scraping ל-AllJobs, Drushim, LinkedIn ודומיהם. | תנאי השימוש שלהם אוסרים את זה, ובפרויקט פורטפוליו זה גם נראה רע. |
| D-03 | מודל snapshots: לכל משרה נשמרים `first_seen_at`, `last_seen_at` ו-`closed_at`. האיסוף רץ פעם ביום. | המקורות מחזירים רק משרות שפתוחות כרגע, בלי היסטוריה. ההיסטוריה נבנית מהאיסוף שלנו. |
| D-04 | משרה נסגרת רק כשהיא חסרה ב**ריצה מוצלחת** של אותה חברה. | כדי שכשל באיסוף לא יסגור בטעות את כל המשרות של החברה. |
| D-05 | משרות שנמצאו בריצה הראשונה מקבלות את הדגל `seen_in_first_run`, ולא נכללות בחישובי משך פתיחה. **חריג:** כשהמקור מספק תאריך פרסום אמין (ב-Greenhouse יש `first_published`), משתמשים בו כתאריך הפתיחה. | תאריך הפתיחה האמיתי שלהן לא ידוע, והן היו מעוותות את הממוצעים. |
| D-06 | בגרסה 1 אין טבלת היסטוריית שינויים במודעה. מספיק `content_hash`. | שכבת ה-Raw כבר שומרת כל משיכה, כך שההיסטוריה לא הולכת לאיבוד. |
| D-07 | שכר לא נכלל בגרסה 1. | כמעט אף מודעה בישראל לא מפרסמת שכר. |
| D-08 | נרמול דו-לשוני (עברית ואנגלית) למיקומים, לטכנולוגיות ולתפקידים, לפי מילונים מוגדרים. | מודעות מופיעות בשתי השפות ועם הרבה וריאציות כתיב. |
| D-09 | Migrations באמצעות Alembic. | זה הסטנדרט לעבודה עם SQLAlchemy. |
| D-10 | ה-ETL מתוזמן על ידי APScheduler בתוך קונטיינר ב-Docker Compose. GitHub Actions משמש ל-CI בלבד. | GitHub Actions לא יכול לגשת ל-DB מקומי. ראו את השאלה הפתוחה Q-01. |
| D-11 | מבנה פרויקט `src/` עם חבילה אחת. מפצלים רק כשיש צורך אמיתי. | בלי תיקיות ריקות ובלי עומק מיותר. |

---

## 3. מקורות נתונים

### 3.1 Connectors

| ATS | Endpoint (לאימות ב-Phase 1) | מה צריך לכל חברה | עדיפות |
|---|---|---|---|
| Greenhouse | `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true` | `board_token` | 1 |
| Comeet | `GET https://www.comeet.co/careers-api/2.0/company/{uid}/positions?token={token}&details=true` | `uid` ו-`token` (נשלפים מדף הקריירה של החברה) | 2 |
| Lever | `GET https://api.lever.co/v0/postings/{site}?mode=json` | `site` | 3 |

### 3.2 רשימת החברות

- הרשימה נשמרת בקובץ `config/companies.yaml`. כל רשומה כוללת שם חברה, ATS, מזהים ו-`enabled`.
- כל חברה **מאומתת ידנית**, כלומר בודקים שה-endpoint מחזיר משרות, לפני שמכניסים אותה לרשימה. לא מניחים מראש איזו חברה משתמשת באיזו מערכת.
- היעד לגרסה 1 הוא 30–60 חברות.

### 3.3 סינון

- נשמרות רק משרות שהמיקום שלהן בישראל, או משרות remote שמשויכות לישראל.
- **כל** התגובה נשמרת בשכבת ה-Raw לפני הסינון, כדי שאפשר יהיה לשנות את כללי הסינון בהמשך.

### 3.4 שדות יעד (ככל שהמקור מספק)

Title, Company, Location, Description, Department, Employment Type, Workplace Type (onsite/hybrid/remote), Publication / Updated Date, Source URL, External ID.

---

## 4. ארכיטקטורה

<div dir="ltr">

```
companies.yaml
     │
     ▼
[Ingestion]  connector לכל ATS ← httpx, retry, rate limit
     │
     ▼
[Raw Layer]  raw.ingestion_runs, raw.source_fetches (JSONB)
     │
     ▼
[ETL]  parse → filter Israel → normalize → extract skills → validate → upsert + snapshot logic
     │                                                      └→ clean.rejected_records
     ▼
[Clean Layer]  clean.jobs, clean.companies, clean.job_technologies, reference dictionaries
     │
     ▼
[Analytics Layer]  Star Schema (views / materialized views)
     │
     ├──→ [FastAPI]  REST + Swagger
     └──→ [Power BI]  Dashboard
```

</div>

### 4.1 Ingestion

- `httpx` עם timeout מוגדר.
- Retry עם exponential backoff (באמצעות `tenacity`) בשגיאות זמניות: timeout, 5xx, 429.
- Rate limiting: השהיה קבועה בין בקשות. הבקשות לכל ATS נשלחות אחת אחרי השנייה, לא במקביל.
- כל ריצה נרשמת ב-`raw.ingestion_runs`, וכל משיכה של חברה נרשמת ב-`raw.source_fetches`, עם הסטטוס, ה-HTTP status, ה-payload ופרטי השגיאה.
- כישלון של חברה אחת לא עוצר את הריצה.

### 4.2 ETL

**Transform**

1. Parsing לפורמט אחיד (`JobRecord` ב-Pydantic), בלי תלות במקור.
2. סינון לישראל.
3. נרמול:
   - **מיקום**: מילון כינויים, למשל `תל אביב`, `Tel Aviv`, `TLV`, `Tel Aviv-Yafo`, `Tel-Aviv` ← `Tel Aviv-Yafo`. לכל עיר משויך אזור (מרכז, צפון, דרום, ירושלים, שרון וכו').
   - **תפקיד**: חוקי מילות מפתח שמסווגים ל-`role_category` (Backend, Frontend, Full Stack, Data, DevOps, QA, Product וכו') ול-`seniority` (Junior, Mid, Senior, Lead, Manager).
   - **תאריכים**: ל-UTC ול-ISO 8601.
   - **טקסט**: הסרת HTML מהתיאור.
4. חילוץ טכנולוגיות: מילון מוגדר (`config/technologies.yaml`) שבו לכל טכנולוגיה יש שם קנוני, קטגוריה וכינויים. החיפוש נעשה עם regex עם גבולות מילה, וצריך לטפל נכון במקרים כמו `C#`, `C++`, `.NET`, `Node.js`, `Go` / `Golang`, ובטקסט בעברית.
5. ולידציה (סעיף 4.3).
6. חישוב `content_hash` על השדות המהותיים.

**Load ולוגיקת ה-snapshot**

- Upsert לפי המפתח הטבעי `(source, company_id, external_id)`, בתוך טרנזקציה לכל חברה.
- משרה חדשה: `first_seen_at` ו-`last_seen_at` מקבלים את זמן הריצה, ו-`is_active = true`.
- משרה קיימת שנמצאה שוב: מתעדכן `last_seen_at`. אם ה-hash השתנה, מתעדכנים גם השדות.
- משרה פעילה שחסרה בריצה **מוצלחת** של החברה: `is_active = false` ו-`closed_at` מקבל את זמן הריצה.
- משרה שנסגרה ומופיעה שוב: נפתחת מחדש (`is_active = true`, `closed_at = null`) ומשהו נרשם בלוג.
- לכל ריצה נרשמים מספרי הרשומות שנוספו, עודכנו, נסגרו ונדחו.

### 4.3 בדיקות איכות נתונים

| בדיקה | פעולה בכישלון |
|---|---|
| שדות חובה חסרים (external_id, title, company) | נדחה ל-`rejected_records` |
| מיקום שלא זוהה | נשמר עם `location_id = null` ונספר בדוח |
| כותרת שלא סווגה לתפקיד | נשמר כ-`Other` ונספר בדוח |
| חברה שהחזירה 0 משרות בעוד שבריצה הקודמת היו לה הרבה | אזהרה בלוג, ולא נסגרות משרות |
| קפיצה חריגה במספר המשרות שנסגרו בריצה | אזהרה בלוג |

---

## 5. מודל הנתונים

### 5.1 Raw (`raw` schema)

- `ingestion_runs`: run_id, started_at, finished_at, status, stats (JSONB)
- `source_fetches`: fetch_id, run_id, company_id, source, fetched_at, http_status, success, payload (JSONB), error

### 5.2 Clean (`clean` schema)

- `companies`: company_id, name, ats, ats_identifier, enabled
- `jobs`: job_id (surrogate), source, company_id (FK), external_id, title, role_category, seniority, location_raw, location_id (FK), employment_type, workplace_type, description_text, url, published_at, first_seen_at, last_seen_at, closed_at, is_active, seen_in_first_run, content_hash, updated_at
  - `UNIQUE (source, company_id, external_id)`
- `job_technologies`: job_id (FK), technology_id (FK), PK משותף
- `rejected_records`: run_id, source, company_id, reason, payload (JSONB)
- מילוני ייחוס: `technologies` (שם, קטגוריה), `locations` (עיר קנונית, אזור). הכינויים נטענים מקבצי ה-YAML.

### 5.3 Analytics (`analytics` schema, Star Schema)

| טבלה | Grain / תוכן |
|---|---|
| `fact_jobs` | שורה לכל משרה: מפתחות למימדים, first_seen, last_seen, closed, is_active, `days_open` (null כשיש `seen_in_first_run`) |
| `dim_company` | חברה |
| `dim_location` | עיר ואזור |
| `dim_date` | תאריך, שבוע, חודש, רבעון, שנה |
| `dim_role` | role_category ו-seniority |
| `dim_technology` | טכנולוגיה וקטגוריה |
| `bridge_job_technology` | קשר רבים-לרבים בין משרות לטכנולוגיות |

השכבה תמומש כ-views או כ-materialized views שמתרעננים בסוף כל ריצת ETL. ספירת המשרות הפעילות בכל יום מחושבת מ-join של `dim_date` לטווח שבין first_seen ל-last_seen.

ה-ERD המלא יתועד ב-`docs/database-design.md`.

---

## 6. API

טכנולוגיה: FastAPI, Pydantic, SQLAlchemy (ORM או parameterized queries בלבד).

| Endpoint | תיאור |
|---|---|
| `GET /health` | בדיקת חיים, כולל חיבור ל-DB וזמן הריצה האחרונה |
| `GET /jobs` | רשימת משרות עם pagination ומסננים: role, location, technology, company, active, date range |
| `GET /jobs/{id}` | פרטי משרה |
| `GET /analytics/technologies` | הטכנולוגיות המבוקשות, עם אפשרות סינון לפי תפקיד |
| `GET /analytics/locations` | התפלגות לפי עיר ואזור |
| `GET /analytics/trends` | משרות חדשות ופעילות לאורך זמן (יום, שבוע או חודש) |
| `GET /analytics/time-open` | משך הפתיחה הממוצע והחציוני לפי תפקיד, טכנולוגיה או חברה |

דרישות: ולידציה של הפרמטרים, פורמט שגיאה אחיד, ותיעוד OpenAPI/Swagger אוטומטי.

---

## 7. Dashboard (Power BI)

**תכולה**: KPIs (סך המשרות הפעילות, משרות חדשות השבוע, משך פתיחה חציוני), התפלגות לפי תפקיד, הטכנולוגיות המובילות, התפלגות גיאוגרפית, מגמות לאורך זמן, השוואת טכנולוגיות בין תפקידים, ומשך פתיחה.

**מסננים**: תפקיד, אזור, טכנולוגיה, טווח תאריכים, חברה.

**חיבור**: ישירות לסכמת `analytics` ב-PostgreSQL.

**נגישות ב-GitHub**: צילומי מסך ב-README, ייצוא ל-PDF ב-`dashboard/`, וקובץ ה-`.pbix` עצמו.

---

## 8. אוטומציה, ניטור ובדיקות

- **תזמון**: קונטיינר `scheduler` עם APScheduler שמריץ ingestion ואז ETL פעם ביום. אפשר גם להריץ ידנית דרך CLI.
- **Logging**: מודול `logging` מרכזי עם פלט מובנה, ותיעוד כל ריצה בטבלאות ה-Raw.
- **בדיקות**:
  - Unit: נרמול, חילוץ טכנולוגיות, סיווג תפקידים, parsing של כל connector (על fixtures של JSON אמיתי שנשמרו מראש), ולוגיקת ה-snapshot.
  - Integration: ETL מול PostgreSQL אמיתי בקונטיינר, ו-API עם `TestClient`.
- **CI (GitHub Actions)**: lint עם `ruff` ו-`pytest`, עם service של PostgreSQL. רץ על כל push ו-PR.

---

## 9. דרישות פונקציונליות

| מזהה | דרישה |
|---|---|
| FR-01 | המערכת מושכת משרות מ-Greenhouse, ובהמשך מ-Comeet ומ-Lever, לרשימת חברות מוגדרת. |
| FR-02 | המערכת שומרת כל תגובה גולמית ב-Raw לפני עיבוד. |
| FR-03 | המערכת מסננת ושומרת רק משרות בישראל. |
| FR-04 | המערכת מנרמלת מיקומים, תפקידים וטכנולוגיות בעברית ובאנגלית. |
| FR-05 | המערכת מזהה כפילויות ומונעת אותן באמצעות מפתח טבעי ו-Upsert. |
| FR-06 | המערכת מחלצת טכנולוגיות מתיאורי המשרות. |
| FR-07 | המערכת מבצעת בדיקות תקינות ומפרידה רשומות שנדחו. |
| FR-08 | המערכת מתחזקת מחזור חיים לכל משרה (first_seen, last_seen, closed). |
| FR-09 | המערכת מספקת שכבה אנליטית במבנה Star Schema שניתנת לשאילתות SQL. |
| FR-10 | המערכת חושפת נתונים ותובנות דרך REST API. |
| FR-11 | המערכת מציגה תובנות ב-Power BI. |
| FR-12 | המערכת מריצה איסוף ו-ETL באופן מתוזמן ויומי. |
| FR-13 | המערכת מתעדת את התוצאות והתקלות של כל ריצה. |
| FR-14 | המערכת כוללת בדיקות אוטומטיות ו-CI. |

## 10. דרישות לא פונקציונליות

- **Reliability**: כשל של מקור או של חברה לא פוגע בנתונים שכבר נשמרו, ולא סוגר משרות (D-04).
- **Maintainability**: קוד מודולרי, עם הפרדה ברורה בין connectors, עיבוד, אחסון ו-API.
- **Extensibility**: הוספת ATS חדש נעשית על ידי connector שמממש ממשק אחיד, בלי לשנות את ה-ETL.
- **Data Integrity**: PK, FK, UNIQUE, טרנזקציות, ו-migrations מנוהלות.
- **Security**: סודות רק ב-`.env`, שלא נכנס ל-git. מצורף `.env.example`.
- **Responsible Collection**: rate limiting, User-Agent מזהה גנרי, ושימוש ב-endpoints ציבוריים בלבד.
- **Testability**: לוגיקה עסקית טהורה, מופרדת מה-I/O.
- **Documentation**: README, ארכיטקטורה, תכנון ה-DB, data dictionary, ותיעוד API.

---

## 11. טכנולוגיות

| תחום | טכנולוגיה |
|---|---|
| שפה | Python 3.13 |
| ניהול סביבה ותלויות | uv (`pyproject.toml` ו-`uv.lock`) |
| HTTP | httpx, tenacity |
| עיבוד | Pandas (לפי הצורך), Pydantic |
| DB | PostgreSQL 16 |
| ORM / Migrations | SQLAlchemy 2.x, Alembic |
| API | FastAPI, Uvicorn |
| תזמון | APScheduler |
| ויזואליזציה | Power BI |
| קונטיינרים | Docker, Docker Compose |
| בדיקות ואיכות | Pytest, ruff |
| CI | GitHub Actions |
| ניהול גרסאות | Git, GitHub |

---

## 12. מבנה הפרויקט

<div dir="ltr">

```
israel-tech-jobs-analytics/
├── src/jobmarket/
│   ├── config.py
│   ├── connectors/        # base.py, greenhouse.py, comeet.py, lever.py
│   ├── ingestion.py
│   ├── processing/        # normalize.py, skills.py, roles.py, validate.py
│   ├── etl.py             # כולל לוגיקת snapshot
│   ├── db/                # models.py, session.py, repositories.py
│   ├── api/               # main.py, routers/, schemas.py
│   ├── scheduler.py
│   └── cli.py
├── config/                # companies.yaml, technologies.yaml, locations.yaml
├── migrations/            # Alembic
├── sql/analytics/         # views של שכבת Analytics
├── tests/                 # unit/, integration/, fixtures/
├── dashboard/             # .pbix, PDF, צילומי מסך
├── docs/                  # SRS.md, architecture.md, database-design.md, data-dictionary.md
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── uv.lock
├── .env.example
├── .gitignore
└── README.md
```

</div>

---

## 13. שלבי פיתוח

הסדר נקבע כך שהאיסוף יתחיל **כמה שיותר מוקדם**, כי כל יום בלי איסוף הוא יום בלי נתוני מגמות.

| שלב | תוכן | תוצר |
|---|---|---|
| 1. Setup ואימות מקורות | git init, מבנה פרויקט, Docker ו-PostgreSQL, אימות ה-endpoints ורשימה ראשונית של חברות ב-Greenhouse | ריפו רץ, ו-`companies.yaml` ראשוני |
| 2. Raw ו-Ingestion מינימלי | מודלים ו-Alembic לשכבת ה-Raw, connector של Greenhouse, retry ולוגים, תזמון יומי | **האיסוף היומי מתחיל לרוץ** |
| 3. Clean ו-ETL | parsing, סינון, נרמול, חילוץ טכנולוגיות, ולידציה, upsert ו-snapshot | `clean.jobs` מתעדכן אחרי כל ריצה |
| 4. Connectors נוספים | Comeet, ואחריו Lever | כיסוי רחב יותר |
| 5. Analytics | Star Schema, שאילתות KPI, משך פתיחה | סכמת `analytics` |
| 6. API | FastAPI, endpoints ובדיקות | Swagger פעיל |
| 7. Dashboard | Power BI | dashboard, צילומי מסך ו-PDF |
| 8. בדיקות ו-CI | השלמת כיסוי, GitHub Actions | CI ירוק |
| 9. תיעוד וסיום | README, ארכיטקטורה, data dictionary, תיאור לקורות החיים | פרויקט מוכן להצגה |

---

## 14. Definition of Done

- נתונים נאספים ממקור חיצוני אמיתי, לפחות Greenhouse, באופן יומי ומתוזמן.
- כל משיכה נשמרת ב-Raw.
- ה-ETL מייצר נתונים מנוקים, בלי כפילויות, עם מחזור חיים תקין לכל משרה.
- שכבת ה-Analytics תומכת בשאילתות מורכבות.
- ה-API מחזיר את כל ה-endpoints שבסעיף 6.
- ה-Dashboard מציג תובנות על נתונים שנאספו לאורך זמן.
- המערכת עולה כולה עם `docker compose up`.
- קיימות בדיקות Unit ו-Integration, וה-CI ירוק.
- README מלא עם הוראות התקנה, הרצה, צילומי מסך והמגבלות.

## 15. מחוץ ל-Scope של גרסה 1

מערכת משתמשים והרשאות, Frontend עצמאי, Machine Learning, נתוני שכר וחיזוי שכר, scraping של אתרי דרושים, עשרות מקורות, פריסה מלאה בענן, והיסטוריית שינויים מלאה למודעות.

---

## 16. שאלות פתוחות

| מזהה | שאלה | הערה |
|---|---|---|
| Q-01 | **איפה ירוץ האיסוף היומי?** | אם הוא רץ על המחשב האישי, כל יום שבו המחשב כבוי הוא יום חסר בנתונים. אפשרויות: (א) מקומי, ומקבלים פערים; (ב) GitHub Actions מתוזמן שכותב ל-PostgreSQL מנוהל בחינם, כמו Neon או Supabase; (ג) VPS קטן. צריך להחליט לפני Phase 2. |
| Q-02 | רשימת החברות הראשונית | נבנה ונאמת אותה ב-Phase 1. |
| Q-03 | הטקסונומיה של התפקידים והוותק | טיוטה ב-Phase 3. |
| Q-04 | Analytics כ-views או כ-materialized views | יוחלט לפי הביצועים ב-Phase 5. |

</div>
