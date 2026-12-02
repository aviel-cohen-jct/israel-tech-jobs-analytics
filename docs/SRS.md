<div dir="rtl">

# Software Requirements Specification (SRS)

## Israel Tech Jobs Analytics

**מאגר:** `israel-tech-jobs-analytics` · **חבילת קוד:** `jobmarket`

| | |
|---|---|
| **גרסה** | 2.7 |
| **תאריך** | 2026-11-16 |
| **סטטוס** | טיוטה לאישור |
| **סוג הפרויקט** | End-to-End Data Engineering & Analytics Platform (פרויקט פורטפוליו) |
| **שפה עיקרית** | Python |
| **הערכת זמן** | 50–70 שעות, בתנאי שמקפידים על ה-scope |

**היסטוריית גרסאות**

| גרסה | שינוי |
|---|---|
| 1.0 | אפיון ראשוני |
| 2.0 | נסגרו מקור הנתונים ומודל ה-snapshots. שכר הוסר מגרסה 1. נוספו נרמול עברית ואנגלית, Alembic ותזמון. מבנה התיקיות פושט. |
| 2.1 | נסגרה Q-01: האיסוף היומי רץ בענן (GitHub Actions ו-Neon). נוספו הפרדה בין סביבות (סעיף 4.0), חיסכון בנפח (D-12) ומעקב נפח (D-13). שכבת ה-Raw עוצבה מחדש בהתאם. |
| 2.2 | PostgreSQL 18 בכל הסביבות, כדי להתאים ל-Neon, שבו נוצר הפרויקט על גרסה 18. |
| 2.3 | תכנון Phase 3: ETL שאפשר לשחזר מ-Raw (D-14). ב-Clean רק משרות בישראל, מכל סוגי התפקידים, עם `is_tech` (D-15). סיווג תפקידים לפי הכותרת. Phase 3 פוצל ל-3א, 3ב ו-3ג. |
| 2.4 | Phase 3ב: נסגרה Q-03 (`config/roles.yaml`). נוסף `employment_type`, הוסר `workplace_type`. שחזור אוטומטי כשהכללים משתנים (D-16). |
| 2.5 | Phase 3ג: חילוץ טכנולוגיות (D-17), `config/technologies.yaml`, טבלאות `technologies` ו-`job_technologies`. נוספה משפחה 12, Security Tools. |
| 2.6 | Comeet הוסרה מהמקורות (D-18). במקומה Ashby, לצד Lever. |
| 2.7 | התפלגות גיאוגרפית הוסרה מהדשבורד, וגם המסנן לפי אזור (D-19). |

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
| D-01 | מקור הנתונים: ה-API הציבורי של לוחות המשרות ב-ATS (Greenhouse, Ashby ו-Lever), לרשימה מוגדרת של חברות ישראליות. *(Comeet הוסרה, ראו D-18)* | חוקי, יציב, מחזיר JSON מובנה. כל ATS הוא connector נפרד, וזה מאפשר להוסיף מקורות בעתיד. |
| D-02 | לא עושים scraping ל-AllJobs, Drushim, LinkedIn ודומיהם. | תנאי השימוש שלהם אוסרים את זה, ובפרויקט פורטפוליו זה גם נראה רע. |
| D-03 | מודל snapshots: לכל משרה נשמרים `first_seen_at`, `last_seen_at` ו-`closed_at`. האיסוף רץ פעם ביום. | המקורות מחזירים רק משרות שפתוחות כרגע, בלי היסטוריה. ההיסטוריה נבנית מהאיסוף שלנו. |
| D-04 | משרה נסגרת רק כשהיא חסרה ב**ריצה מוצלחת** של אותה חברה. | כדי שכשל באיסוף לא יסגור בטעות את כל המשרות של החברה. |
| D-05 | משרות שנמצאו בריצה הראשונה מקבלות את הדגל `seen_in_first_run`, ולא נכללות בחישובי משך פתיחה. **חריג:** כשהמקור מספק תאריך פרסום אמין (ב-Greenhouse יש `first_published`), משתמשים בו כתאריך הפתיחה. | תאריך הפתיחה האמיתי שלהן לא ידוע, והן היו מעוותות את הממוצעים. |
| D-06 | בשכבת ה-Clean אין טבלת היסטוריית שינויים במודעה. מספיק `content_hash`. | שכבת ה-Raw שומרת כל גרסה של כל מודעה (D-12), כך שההיסטוריה לא הולכת לאיבוד. |
| D-07 | שכר לא נכלל בגרסה 1. | כמעט אף מודעה בישראל לא מפרסמת שכר. |
| D-08 | נרמול דו-לשוני (עברית ואנגלית) למיקומים, לטכנולוגיות ולתפקידים, לפי מילונים מוגדרים. | מודעות מופיעות בשתי השפות ועם הרבה וריאציות כתיב. |
| D-09 | Migrations באמצעות Alembic. | זה הסטנדרט לעבודה עם SQLAlchemy. |
| D-10 | **שתי סביבות** (סעיף 4.0). **פיתוח:** במחשב המקומי, עם PostgreSQL ב-Docker. **ייצור:** GitHub Actions מריץ איסוף ו-ETL פעם ביום, וכותב ל-PostgreSQL מנוהל בחינם ב-Neon. Power BI קורא מ-Neon. *(סוגר את Q-01)* | איסוף שתלוי במחשב האישי יוצר חורים בנתונים בכל יום שהמחשב כבוי, ושרת חיצוני לא יכול לכתוב למחשב ביתי. ההפרדה מגינה על הנתונים האמיתיים מפני באגים בזמן פיתוח. |
| D-11 | מבנה פרויקט `src/` עם חבילה אחת. מפצלים רק כשיש צורך אמיתי. | בלי תיקיות ריקות ובלי עומק מיותר. |
| D-12 | **חיסכון בנפח:** בכל משיכה נשמרים פרטי המשיכה ורשימת המזהים של המשרות שנראו. התוכן המלא של משרה נשמר רק כשהיא חדשה או שהתוכן שלה השתנה (לפי hash). | רוב המשרות לא משתנות מיום ליום. שמירה של כל התשובה בכל יום הייתה ממלאת את מגבלת ה-1GB של Neon תוך חודשים. כך עדיין אפשר לשחזר את כל ההיסטוריה ולהריץ את ה-ETL מחדש. |
| D-13 | **מעקב נפח:** בכל ריצה נרשם גודל מסד הנתונים. מעל 80% מהמגבלה נרשמת אזהרה בדוח הריצה. | כשמגיעים למגבלה ב-Neon, כתיבות נכשלות. עדיף לדעת מראש. |
| D-14 | **ETL שאפשר לשחזר:** ה-ETL מעבד את ריצות האיסוף אחת אחרי השנייה, לפי `run_id`, וזוכר ב-`clean.etl_state` את הריצה האחרונה שעובדה. כל הזמנים נלקחים מ-`started_at` של הריצה, אף פעם לא מהשעון (`now()`). `transform --rebuild` מוחק את Clean ומעבד מחדש את כל הריצות מהראשונה. בדיקה אוטומטית מוודאת שעיבוד יומי ושחזור מלא נותנים תוצאה זהה. | כללי הנרמול והסיווג ישתנו. בזכות D-14 תיקון כלל מתקן גם את כל ההיסטוריה, ולא רק את העתיד. |
| D-15 | **מה נכנס ל-Clean:** רק משרות בישראל (כ-26% מהמשרות שנאספו ב-2026-11-09). כל סוגי התפקידים נשמרים, כולל לא טכנולוגיים, עם `role_category` ודגל `is_tech`. הסיווג נעשה לפי **הכותרת**, ולא לפי המחלקה. | הפרויקט חוקר את השוק הישראלי. משרות חו"ל נשארות ב-Raw ואפשר להחזיר אותן בשחזור (D-14). שמות המחלקות משתנים מחברה לחברה ומערבבים תפקידים, והכותרת מתארת את התפקיד עצמו. |
| D-16 | **שחזור אוטומטי כשהכללים משתנים:** ב-`clean.etl_state` נשמרת טביעת אצבע (hash) של `locations.yaml`, של `roles.yaml` ושל `ETL_VERSION`. אם היא שונה מהכללים הנוכחיים, `transform` מבצע שחזור מלא לבד. שינוי בקוד שמשנה תוצאות מחייב העלאה של `ETL_VERSION`. | כך תיקון כלל בקובץ YAML חל על כל ההיסטוריה גם בענן, בלי פעולה ידנית. |
| D-17 | **חילוץ טכנולוגיות:** רק טכנולוגיות **עם שם** (Python, AWS, Claude Code), בלי מושגים כלליים (AI, cloud, microservices). רק צורות כתיבה שאי אפשר לבלבל עם אנגלית רגילה: מילים דו-משמעיות מותאמות לפי אותיות גדולות (`Excel` מול `excel`), וביטויים כמו `R&D` ו-`Go-To-Market` נמחקים לפני החיפוש. טכנולוגיה בלי כתיב בטוח לא נכללת (`R`). **כל אזכור נספר**, בלי להבדיל בין דרישה ליתרון. מחפשים בכותרת ובתיאור, בכל המשרות. לכל טכנולוגיה משפחה אחת (`category`). | בנתונים האמיתיים `R` הופיע 95 פעמים וכולן היו `R&D`, ו-`AI` הופיע ב-229 משרות, בעיקר בטקסט שיווקי. הבחנה בין דרישה ליתרון לא אמינה, כי המבנה שונה בכל חברה. |
| D-18 | **רק מקורות שהבעלים שלהם פרסמו לשימוש ציבורי.** Comeet הוסרה: ה-API שלה דורש `token` שמנהל המערכת של החברה מקבל בהגדרות הפנימיות. העובדה שה-`token` מופיע בקוד של דף הקריירה הציבורי לא הופכת אותו למורשה לשימוש של צד שלישי. לא שולפים מפתחות מדפים. במקום Comeet: **Ashby**, שה-API של לוח המשרות שלה פתוח בלי מפתח. משרות ב-Ashby עם `isListed = false` (נגישות רק בקישור ישיר) לא נאספות. | יושרה קודמת לכיסוי. בגרסה 2.0 של האפיון נכתב בטעות שה-`token` "נשלף מדף הקריירה". הטעות זוהתה ב-2026-11-16, לפני שנכתב קוד. בנוסף, monday, שהייתה הסיבה העיקרית ל-Comeet, כבר לא מפרסמת בה משרות. |
| D-19 | **אין בדשבורד התפלגות גיאוגרפית.** גרף הערים ומסנן האזור הוסרו מסעיף 7. הדוח `analytics.jobs_by_city` וה-endpoint שלו ב-API נשארים, כנתון גולמי ולא כמסקנה. | **הטיית מדגם.** אנחנו אוספים רק מחברות שמפרסמות משרות ב-Greenhouse, ב-Ashby או ב-Lever, בדרך מותרת (D-18). אלה בעיקר חברות תוכנה צעירות, שיושבות בתל אביב ובהרצליה. חברות גדולות בחיפה, ביקנעם ובבאר שבע משתמשות במערכות אחרות, ולכן לא נכנסו לרשימה. ב-2026-11-23 הנתונים הראו 85% מהמשרות בתל אביב ו-13% בהרצליה. **זה נכון לגבי 35 החברות שלנו, אבל גרף "איפה העבודה" היה מוביל למסקנה שגויה על השוק כולו.** אם בעתיד ייאספו חברות מהצפון ומהדרום, אפשר לשקול להחזיר את הגרף. |

---

## 3. מקורות נתונים

### 3.1 Connectors

| ATS | Endpoint (לאימות ב-Phase 1) | מה צריך לכל חברה | עדיפות |
|---|---|---|---|
| Greenhouse | `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true` | `board_token` | 1 |
| Ashby | `GET https://api.ashbyhq.com/posting-api/job-board/{job_board_name}` | `job_board_name` | 2 |
| Lever | `GET https://api.lever.co/v0/postings/{site}?mode=json` | `site` | 3 |
| ~~Comeet~~ | ~~דורש `token` של החברה~~ | ✘ **הוסרה** (D-18) | — |

### 3.2 רשימת החברות

- הרשימה נשמרת בקובץ `config/companies.yaml`. כל רשומה כוללת שם חברה, ATS, מזהים ו-`enabled`.
- כל חברה **מאומתת ידנית**, כלומר בודקים שה-endpoint מחזיר משרות, לפני שמכניסים אותה לרשימה. לא מניחים מראש איזו חברה משתמשת באיזו מערכת.
- היעד לגרסה 1 הוא 30–60 חברות.

### 3.3 סינון

- נשמרות רק משרות שהמיקום שלהן בישראל, או משרות remote שמשויכות לישראל.
- **כל** המשרות, כולל משרות מחוץ לישראל, נשמרות בשכבת ה-Raw לפני הסינון (בכפוף ל-D-12), כדי שאפשר יהיה לשנות את כללי הסינון בהמשך.

### 3.4 שדות יעד (ככל שהמקור מספק)

Title, Company, Location, Description, Department, Employment Type, Workplace Type (onsite/hybrid/remote), Publication / Updated Date, Source URL, External ID.

---

## 4. ארכיטקטורה

### 4.0 סביבות

| | פיתוח | ייצור |
|---|---|---|
| **מיקום** | המחשב המקומי | ענן |
| **מסד נתונים** | PostgreSQL 18 ב-Docker Compose (פורט 5433) | Neon, PostgreSQL 18 מנוהל, תוכנית חינמית |
| **מי מריץ** | המפתח, ידנית (`uv run ...`) | GitHub Actions, אוטומטית פעם ביום |
| **נתונים** | נתוני ניסיון. מותר למחוק | ההיסטוריה האמיתית. לא נוגעים ידנית |
| **צרכנים** | בדיקות ופיתוח | Power BI |
| **כתובת ה-DB** | קובץ `.env` | GitHub Secret בשם `DATABASE_URL` |

הקוד זהה בשתי הסביבות. ההבדל היחיד הוא כתובת מסד הנתונים.

<div dir="ltr">

```
 PRODUCTION (cloud, daily)                             DEVELOPMENT (local PC)
┌───────────────────────────────────────────┐        ┌───────────────────────────┐
│ GitHub Actions (collect.yml, cron)        │        │ code + tests (uv run)     │
│   collect → raw → ETL → clean → analytics │        │        │                  │
│                  │                        │        │        ▼                  │
│                  ▼                        │        │ Docker Postgres (5433)    │
│           Neon Postgres ──► Power BI      │        └─────────────┬─────────────┘
└───────────────────────────────────────────┘                      │ git push
                                                                   ▼
                                               GitHub Actions (ci.yml): lint + tests
```

</div>

### 4.1 זרימת הנתונים

<div dir="ltr">

```
companies.yaml
     │
     ▼
[Ingestion]  connector לכל ATS ← httpx, retry, rate limit
     │
     ▼
[Raw Layer]  raw.ingestion_runs, raw.source_fetches, raw.job_payloads (JSONB, new/changed only)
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

### 4.2 Ingestion

- `httpx` עם timeout מוגדר.
- Retry עם exponential backoff (באמצעות `tenacity`) בשגיאות זמניות: timeout, 5xx, 429.
- Rate limiting: השהיה קבועה בין בקשות. הבקשות לכל ATS נשלחות אחת אחרי השנייה, לא במקביל.
- כל ריצה נרשמת ב-`raw.ingestion_runs`. כל משיכה של חברה נרשמת ב-`raw.source_fetches`, עם הסטטוס, ה-HTTP status, מספר המשרות, רשימת המזהים שנראו ופרטי השגיאה.
- התוכן של כל משרה נשמר ב-`raw.job_payloads` רק אם הוא חדש או שונה מהגרסה האחרונה שנשמרה (D-12).
- כישלון של חברה אחת לא עוצר את הריצה.
- בסוף כל ריצה נרשם גודל מסד הנתונים (D-13).

### 4.3 ETL

**Transform**

1. Parsing לפורמט אחיד (`JobRecord` ב-Pydantic), בלי תלות במקור.
2. סינון לישראל.
3. נרמול:
   - **מיקום**: מילון כינויים, למשל `תל אביב`, `Tel Aviv`, `TLV`, `Tel Aviv-Yafo`, `Tel-Aviv` ← `Tel Aviv-Yafo`. לכל עיר משויך אזור (מרכז, צפון, דרום, ירושלים, שרון וכו').
   - **תפקיד**: חוקי מילות מפתח שמסווגים ל-`role_category` (Backend, Frontend, Full Stack, Data, DevOps, QA, Product וכו') ול-`seniority` (Junior, Mid, Senior, Lead, Manager).
   - **תאריכים**: ל-UTC ול-ISO 8601.
   - **טקסט**: הסרת HTML מהתיאור.
4. חילוץ טכנולוגיות: מילון מוגדר (`config/technologies.yaml`) שבו לכל טכנולוגיה יש שם קנוני, קטגוריה וכינויים. החיפוש נעשה עם regex עם גבולות מילה, וצריך לטפל נכון במקרים כמו `C#`, `C++`, `.NET`, `Node.js`, `Go` / `Golang`, ובטקסט בעברית.
5. ולידציה (סעיף 4.4).
6. חישוב `content_hash` על השדות המהותיים.

**Load ולוגיקת ה-snapshot**

- Upsert לפי המפתח הטבעי `(source, company_id, external_id)`, בתוך טרנזקציה לכל חברה.
- משרה חדשה: `first_seen_at` ו-`last_seen_at` מקבלים את זמן הריצה, ו-`is_active = true`.
- משרה קיימת שנמצאה שוב: מתעדכן `last_seen_at`. אם ה-hash השתנה, מתעדכנים גם השדות.
- משרה פעילה שחסרה בריצה **מוצלחת** של החברה: `is_active = false` ו-`closed_at` מקבל את זמן הריצה.
- משרה שנסגרה ומופיעה שוב: נפתחת מחדש (`is_active = true`, `closed_at = null`) ומשהו נרשם בלוג.
- לכל ריצה נרשמים מספרי הרשומות שנוספו, עודכנו, נסגרו ונדחו.

### 4.4 בדיקות איכות נתונים

| בדיקה | פעולה בכישלון |
|---|---|
| שדות חובה חסרים (external_id, title, company) | נדחה ל-`rejected_records` |
| מיקום שלא זוהה | נשמר עם `location_id = null` ונספר בדוח |
| כותרת שלא סווגה לתפקיד | נשמר כ-`Other` ונספר בדוח |
| חברה שהחזירה 0 משרות בעוד שבריצה הקודמת היו לה הרבה | אזהרה בלוג, ולא נסגרות משרות |
| קפיצה חריגה במספר המשרות שנסגרו בריצה | אזהרה בלוג |
| גודל מסד הנתונים מעל 80% מהמגבלה | אזהרה בדוח הריצה (D-13) |
| כתיבה למסד הנתונים נכשלת (למשל בגלל מגבלת נפח) | הריצה מסומנת כנכשלה, ולא נסגרות משרות (D-04) |

---

## 5. מודל הנתונים

### 5.1 Raw (`raw` schema)

- `ingestion_runs`: run_id, started_at, finished_at, status, environment, db_size_bytes, stats (JSONB)
- `source_fetches`: fetch_id, run_id, source, company_key, fetched_at, http_status, success, jobs_count, seen_external_ids (מערך), error
- `job_payloads`: payload_id, source, company_key, external_id, content_hash, payload (JSONB), first_fetched_at, fetch_id (FK)
  - `UNIQUE (source, company_key, external_id, content_hash)`: אותה גרסה של משרה לא נשמרת פעמיים.

**זיהוי חברה:** השכבה הגולמית מזהה חברה לפי `(source, company_key)`, למשל `greenhouse` ו-`wizinc`, בלי מפתח זר לטבלת חברות. השכבה הגולמית עצמאית ולא תלויה בשכבות אחרות. הקישור לטבלת החברות נעשה ב-ETL (החלטה מ-2026-11-09).

**שחזור:** מ-`seen_external_ids` של כל משיכה אפשר לשחזר אילו משרות היו פתוחות בכל יום. מ-`job_payloads` אפשר לשחזר את התוכן של כל משרה בכל נקודת זמן. לכן אפשר להריץ את ה-ETL מחדש על כל ההיסטוריה.

### 5.2 Clean (`clean` schema)

- `companies`: company_id, source, company_key, name. `UNIQUE (source, company_key)`. השם נלקח מ-`companies.yaml`.
- `jobs`: job_id (surrogate), company_id (FK), external_id, title, location_raw, location_id (FK, null כשהעיר לא זוהתה), department (לידיעה בלבד), description_text (בלי HTML), url, published_at, first_seen_at, last_seen_at, closed_at, is_active, seen_in_first_run, content_hash, content_updated_at
  - `UNIQUE (company_id, external_id)`
  - כל הזמנים, חוץ מ-`published_at`, נלקחים מ-`started_at` של ריצת האיסוף (D-14).
  - `seen_in_first_run` נקבע **לכל חברה**: המשרה הייתה כבר במשיכה המוצלחת הראשונה מאותה חברה.
  - סיווג לפי הכותרת (Phase 3ב, `config/roles.yaml`): role_category (21 סוגים, כולל `Other`), is_tech, seniority (כולל `Not specified`: לא ממציאים רמה שלא נכתבה), employment_type (`Full-time`, `Temporary`, `Part-time`).
  - `workplace_type` הוסר: רק 2 מתוך 280 משרות ציינו אותו.
- `technologies`: technology_id, name, category (12 משפחות). נטען מ-`config/technologies.yaml`.
- `job_technologies`: job_id (FK, `ON DELETE CASCADE`), technology_id (FK), PK משותף. טבלת קישור רבים-לרבים: שורה לכל זוג של משרה וטכנולוגיה שמוזכרת בה.
- `rejected_records`: run_id, source, company_id, reason, payload (JSONB). **נדחה ל-Phase 3ב.** בינתיים רשומה פגומה נספרת ונרשמת בלוג.
- `etl_state`: הריצה האחרונה שעובדה (D-14)
- מילוני ייחוס: `technologies` (שם, משפחה), `locations` (עיר קנונית, אזור). הכינויים נטענים מקבצי ה-YAML.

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
| `GET /analytics/overview` | המספרים הראשיים. *(נוסף ב-2026-11-18)* |
| `GET /analytics/roles` | משרות פתוחות לפי תחום. *(נוסף ב-2026-11-18)* |
| `GET /analytics/technologies` | הטכנולוגיות המבוקשות, עם אפשרות סינון לפי תפקיד |
| `GET /analytics/locations` | התפלגות לפי עיר ואזור |
| `GET /analytics/trends` | משרות שנפתחו, נסגרו ופתוחות לאורך זמן (יום, שבוע או חודש) |
| `GET /analytics/time-open` | משך הפתיחה הממוצע והחציוני: כללי, ולפי תחום, עם מספר המשרות שכל שורה מבוססת עליהן. *(חיתוך לפי טכנולוגיה או חברה נדחה עד שיצטברו נתונים: היום הוא ייתן קבוצות של משרה אחת. 2026-11-17)* |

דרישות: ולידציה של הפרמטרים, פורמט שגיאה אחיד, ותיעוד OpenAPI/Swagger אוטומטי. ה-API קורא בלבד: כל בקשה רצה בטרנזקציה של `READ ONLY`. הוא רץ במחשב המקומי ולא נפרס לענן.

---

## 7. Dashboard (Power BI)

**תכולה**: KPIs (סך המשרות הפעילות, משרות חדשות השבוע, משך פתיחה חציוני), התפלגות לפי תפקיד, הטכנולוגיות המובילות, מגמות לאורך זמן, השוואת טכנולוגיות בין תפקידים, ומשך פתיחה.

**מסננים**: תפקיד, טכנולוגיה, טווח תאריכים, חברה.

**הוסר:** התפלגות גיאוגרפית ומסנן לפי אזור, בגלל הטיית מדגם (D-19).

**חיבור**: ישירות לסכמת `analytics` במסד הנתונים של הייצור (Neon).

**נגישות ב-GitHub**: צילומי מסך ב-README, ייצוא ל-PDF ב-`dashboard/`, וקובץ ה-`.pbix` עצמו.

---

## 8. אוטומציה, ניטור ובדיקות

- **תזמון**: workflow בשם `collect.yml` ב-GitHub Actions, עם `schedule` (cron) **פעמיים ביום, בדקות לא עגולות** (04:17 ו-16:17 UTC), ואפשרות הפעלה ידנית (`workflow_dispatch`). ה-workflow מריץ ingestion ואחריו ETL דרך ה-CLI של הפרויקט. אותה פקודת CLI רצה גם מקומית. **למה פעמיים:** GitHub לא מבטיח ריצות מתוזמנות, ובעומס הוא מדלג עליהן, בעיקר בשעות עגולות. הריצה השנייה היא גיבוי, ובזכות D-12 היא כמעט לא צורכת נפח.
- **סודות**: כתובת מסד הנתונים של הייצור שמורה כ-GitHub Secret, ולא בקוד או בקבצים.
- **קונטיינר worker מקומי**: אופציונלי, לעתיד. למי שרוצה להריץ את כל המערכת אצלו בלי ענן. כבוי כברירת מחדל (Compose profile).
- **ריצה שנכשלה**: GitHub שולח התראה במייל כש-workflow נכשל.
- **Logging**: מודול `logging` מרכזי עם פלט מובנה, ותיעוד כל ריצה בטבלאות ה-Raw.
- **בדיקות**:
  - Unit: נרמול, חילוץ טכנולוגיות, סיווג תפקידים, parsing של כל connector (על fixtures של JSON אמיתי שנשמרו מראש), ולוגיקת ה-snapshot.
  - Integration: ETL מול PostgreSQL אמיתי בקונטיינר, ו-API עם `TestClient`.
- **CI (GitHub Actions)**: workflow בשם `ci.yml`. מריץ lint עם `ruff` ו-`pytest`, עם service זמני של PostgreSQL. רץ על כל push ו-PR. **לא** נוגע במסד הנתונים של הייצור.

---

## 9. דרישות פונקציונליות

| מזהה | דרישה |
|---|---|
| FR-01 | המערכת מושכת משרות מ-Greenhouse, Ashby ו-Lever, לרשימת חברות מוגדרת. |
| FR-02 | המערכת שומרת את הנתונים הגולמיים ב-Raw לפני עיבוד, באופן שמאפשר לשחזר את כל ההיסטוריה (D-12). |
| FR-03 | המערכת מסננת ושומרת רק משרות בישראל. |
| FR-04 | המערכת מנרמלת מיקומים, תפקידים וטכנולוגיות בעברית ובאנגלית. |
| FR-05 | המערכת מזהה כפילויות ומונעת אותן באמצעות מפתח טבעי ו-Upsert. |
| FR-06 | המערכת מחלצת טכנולוגיות מתיאורי המשרות. |
| FR-07 | המערכת מבצעת בדיקות תקינות ומפרידה רשומות שנדחו. |
| FR-08 | המערכת מתחזקת מחזור חיים לכל משרה (first_seen, last_seen, closed). |
| FR-09 | המערכת מספקת שכבה אנליטית במבנה Star Schema שניתנת לשאילתות SQL. |
| FR-10 | המערכת חושפת נתונים ותובנות דרך REST API. |
| FR-11 | המערכת מציגה תובנות ב-Power BI. |
| FR-12 | המערכת מריצה איסוף ו-ETL באופן מתוזמן ויומי בענן, בלי תלות במחשב האישי. |
| FR-13 | המערכת מתעדת את התוצאות והתקלות של כל ריצה. |
| FR-14 | המערכת כוללת בדיקות אוטומטיות ו-CI. |

## 10. דרישות לא פונקציונליות

- **Reliability**: כשל של מקור או של חברה לא פוגע בנתונים שכבר נשמרו, ולא סוגר משרות (D-04).
- **Maintainability**: קוד מודולרי, עם הפרדה ברורה בין connectors, עיבוד, אחסון ו-API.
- **Extensibility**: הוספת ATS חדש נעשית על ידי connector שמממש ממשק אחיד, בלי לשנות את ה-ETL.
- **Data Integrity**: PK, FK, UNIQUE, טרנזקציות, ו-migrations מנוהלות.
- **Security**: סודות רק ב-`.env`, שלא נכנס ל-git, וב-GitHub Secrets בסביבת הייצור. מצורף `.env.example`.
- **Storage Efficiency**: עמידה במגבלת הנפח של מסד הנתונים בענן לאורך זמן (D-12, D-13).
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
| DB | PostgreSQL 18 בכל הסביבות: Docker בפיתוח, Neon בייצור, שירות זמני ב-CI |
| ORM / Migrations | SQLAlchemy 2.x, Alembic |
| API | FastAPI, Uvicorn |
| תזמון | GitHub Actions (cron) |
| ויזואליזציה | Power BI |
| קונטיינרים | Docker, Docker Compose |
| בדיקות ואיכות | Pytest, ruff |
| CI ואיסוף יומי | GitHub Actions |
| ניהול גרסאות | Git, GitHub |

---

## 12. מבנה הפרויקט

<div dir="ltr">

```
israel-tech-jobs-analytics/
├── src/jobmarket/
│   ├── config.py
│   ├── connectors/        # base.py, greenhouse.py, ashby.py, lever.py
│   ├── ingestion.py
│   ├── processing/        # normalize.py, skills.py, roles.py, validate.py
│   ├── etl.py             # כולל לוגיקת snapshot
│   ├── db/                # models.py, session.py, repositories.py
│   ├── api/               # main.py, routers/, schemas.py
│   └── cli.py             # entry point: collect, etl (local and in GitHub Actions)
├── .github/workflows/     # ci.yml (tests on push), collect.yml (daily collection)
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
| 2. Raw ו-Ingestion, מקומי ובענן | מודלים ו-Alembic לשכבת ה-Raw, connector של Greenhouse, retry ולוגים, CLI. אחר כך: חשבון Neon, GitHub Secret ו-`collect.yml` | **האיסוף הגולמי רץ בענן כל יום.** ההיסטוריה מתחילה להצטבר עוד לפני שה-ETL קיים, וה-ETL ירוץ עליה בדיעבד |
| 3א. Clean ו-ETL בסיסי | טבלאות Clean, סינון לישראל, נרמול מיקומים, הסרת HTML, מחזור חיים של משרות (D-03, D-04), ETL שאפשר לשחזר (D-14), `jobmarket transform` ב-`collect.yml` | `clean.jobs` מתעדכן אחרי כל ריצה |
| 3ב. סיווג תפקידים | `role_category`, `seniority` ו-`is_tech`, לפי מילות מפתח בכותרת (Q-03) | כל משרה מסווגת |
| 3ג. טכנולוגיות | `technologies.yaml` וחילוץ מהתיאור | `clean.job_technologies` |
| 4. Connectors נוספים ✅ | חברות נוספות ב-Greenhouse, connector ל-Ashby, ואחריו Lever | **35 חברות** (Greenhouse 27, Ashby 6, Lever 2), כ-390 משרות בישראל |
| 5. Analytics ✅ | Star Schema, שאילתות KPI, משך פתיחה | סכמת `analytics`: 14 `views`. אומת בענן ב-2026-11-17 |
| 6. API ✅ | FastAPI, endpoints ובדיקות | Swagger פעיל: 9 `endpoints`, עם צילומי מסך ב-`README` |
| 7. Dashboard | Power BI | dashboard, צילומי מסך ו-PDF |
| 8. בדיקות ו-CI ✅ | השלמת כיסוי, GitHub Actions | CI ירוק, כיסוי 98%, רצפה של 95% ב-CI |
| 9. תיעוד וסיום | README, ארכיטקטורה, data dictionary, תיאור לקורות החיים | פרויקט מוכן להצגה |

---

## 14. Definition of Done

- נתונים נאספים ממקור חיצוני אמיתי, לפחות Greenhouse, באופן יומי ומתוזמן.
- האיסוף היומי רץ בענן באופן אוטומטי, בלי תלות במחשב האישי.
- כל משיכה נשמרת ב-Raw.
- ה-ETL מייצר נתונים מנוקים, בלי כפילויות, עם מחזור חיים תקין לכל משרה.
- שכבת ה-Analytics תומכת בשאילתות מורכבות.
- ה-API מחזיר את כל ה-endpoints שבסעיף 6.
- ה-Dashboard מציג תובנות על נתונים שנאספו לאורך זמן.
- המערכת עולה כולה עם `docker compose up`, לפיתוח ולהדגמה.
- קיימות בדיקות Unit ו-Integration, וה-CI ירוק.
- README מלא עם הוראות התקנה, הרצה, צילומי מסך והמגבלות.

## 15. מחוץ ל-Scope של גרסה 1

מערכת משתמשים והרשאות, Frontend עצמאי, Machine Learning, נתוני שכר וחיזוי שכר, scraping של אתרי דרושים, עשרות מקורות, פריסה מלאה בענן (בענן רצים רק האיסוף היומי ומסד הנתונים, וה-API לא נפרס), והיסטוריית שינויים מלאה למודעות.

---

## 16. שאלות פתוחות

| מזהה | שאלה | הערה |
|---|---|---|
| ~~Q-01~~ | ~~איפה ירוץ האיסוף היומי?~~ | ✅ **נסגרה ב-2026-11-09:** בענן, עם GitHub Actions ו-Neon. ראו D-10. |
| ~~Q-02~~ | ~~רשימת החברות הראשונית~~ | ✅ **נסגרה ב-Phase 1:** 18 חברות ב-Greenhouse. הרחבה שוטפת. |
| ~~Q-03~~ | ~~הטקסונומיה של התפקידים והוותק~~ | ✅ **נסגרה ב-2026-11-11:** `config/roles.yaml`. כללים מסודרים, והראשון שמתאים מנצח. |
| ~~Q-04~~ | ~~Analytics כ-views או כ-materialized views~~ | ✅ **נסגרה ב-2026-11-16:** `views` רגילים. הנתונים קטנים, ולכן אין צורך בשמירת תוצאות ובשלב רענון. |
| Q-05 | מה Neon עושה בפועל כשמגיעים למגבלת הנפח? | לפי התיעוד העדכני, כתיבות נכשלות וקריאות ממשיכות. דף מחירים ישן מתאר השעיה של המסד. נוודא כשנפתח את החשבון ב-Phase 2. |

</div>
