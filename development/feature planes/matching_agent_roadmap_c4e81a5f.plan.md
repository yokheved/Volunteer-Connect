---
name: Matching agent roadmap
overview: Everything left to make the system work end to end. Two custom MCP tools (search_volunteers, check_volunteer_schedule); volunteer About Me and completed tasks indexed in a Supabase pgvector store from domain events; a Deep Agent worker in backend/agent that runs hard rules, three semantic rounds, the Google Maps check down the ranked list until seven pass, and an LLM ranking that returns six; then the matching UI, the table requirement, design and final delivery.
todos:
  - id: stage-0
    content: Revert get_volunteer_details on branch tools and update the docs to two tools, the RAG design and the matching flow
    status: completed
  - id: stage-1
    content: Infrastructure (manual) - Supabase project with pgvector and tables, Ollama with bge-m3, Anthropic and Tavily API keys
    status: pending
  - id: stage-2
    content: About Me required for volunteers; hard schedule rule (full timeslot in availability, no overlap) in search_volunteers without Google
    status: completed
  - id: stage-3
    content: RAG in backend/agent - Ollama client, vector store, event-driven indexer, reindex and seed scripts
    status: completed
  - id: stage-4
    content: Matching requests (POST/GET /api/matching) and the agent worker - pipeline, Google check, Deep Agent ranking, JSON validation
    status: completed
  - id: stage-5
    content: Matching UI on the search page - request description, polling, 3 results then Show More, score and explanation
    status: completed
  - id: stage-6
    content: Requirement 4.3 - the agent's results as a table with each volunteer's match level (score, bar, label)
    status: completed
  - id: stage-7
    content: Design - shared visual language, header and navigation, loading/empty/error states, mobile
    status: pending
  - id: stage-8
    content: End-to-end run, README run instructions, defense preparation
    status: pending
isProject: false
---

# תוכנית עבודה: RAG, סוכן התאמה, והשלמת המערכת

## Context
הסוכן צריך להחזיר את המתנדבים שמתאימים לבקשה, אחרי כללים קשיחים וחיפוש סמנטי (סעיפים 5, 6, 11 בדרישות). ההחלטות:
- שני MCP tools בלבד: `search_volunteers`, `check_volunteer_schedule`. `get_volunteer_details` בוטל, `get_volunteer_history` לא נבנה.
- ה-RAG מכיל About Me ומשימות שהושלמו, כל פריט עם `volunteer_id`.
- **About Me חובה לכל מתנדב** (נאכף בקוד).
- בדיקת לו"ז במסד (זמינות שבועית + חפיפה עם משימות מאושרות) היא **כלל קשיח, לפני** החיפוש הסמנטי. בדיקת **Google Maps**, היקרה, **אחרי** הדירוג.
- 3 סבבי חיפוש סמנטי, מיון לפי ממוצע; מתנדב בלי וקטורים שחזרו מקבל ממוצע 0.
- **7** מתנדבים נשלחים ל-LLM בכוונה. ה-LLM פוסל **רק אחד, ורק אם קיבל 7**, ולכן מחזיר בדיוק 6. אם קיבל פחות מ-7 הוא מדרג את כולם ולא פוסל אף אחד.
- לכל בקשת התאמה יש `id` משלה, כדי שכמה בקשות ירוצו בו זמנית.
- ההסבר של הסוכן לא מצטט שמות או פרטים מבקשות קודמות.

כל שלב בבראנץ משלו ובקומיט/ים משלו, בלי push עד שמבקשים.

---

## שלב 0: סגירת הבראנץ `tools`
- הבראנץ `tools` כבר ב-GitHub (`origin/tools` = `8a57868`), ולכן לא `reset` אלא `git revert 8a57868` (קומיט חדש שמבטל את `get_volunteer_details`, בלי force push).
- עדכון תיעוד לפי ה-Context והזרימה בשלב 4: `README.md`, `docs/architecture.md`, `docs/features.md`, `docs/testing.md`, `docs/requirements.md`, `docs/data-model.md`, `docs/api.md` (endpoints מתוכננים).

## שלב 1: תשתיות (ידני, בהנחיה)
- Supabase: לשחזר/לפתוח פרויקט, להשתמש במחרוזת Session pooler, `create extension vector`, טבלת `volunteer_embeddings (id text pk, volunteer_id int, type text, category text, content text, embedding vector(1024))` + אינדקס על `volunteer_id`, וטבלת `index_cursor`.
- Ollama + `ollama pull bge-m3`.
- `ANTHROPIC_API_KEY`, `TAVILY_API_KEY`; עדכון `backend/.env.example`.

## שלב 2: About Me חובה + כלל לו"ז קשיח (בראנץ `matching-rules`)
**About Me חובה**
- `app/commands/register_user.py`: שדה `about_me`; חובה ולא ריק כשהתפקידים כוללים `VOLUNTEER`.
- `app/commands/update_user_profile.py`: אם `VOLUNTEER` בתפקידים, About Me לא יכול להיות ריק (גם כשמוסיפים את התפקיד). הבדיקה `test_volunteer_can_clear_about_me_and_goal` משתנה: ניקוי About Me נדחה, ניקוי היעד עדיין מותר.
- פרונט: `RegisterPage.jsx` (שדה חדש למתנדב), `ProfilePage.jsx` (חובה).
- מתנדבים קיימים בלי About Me: לא נמחקים; בחיפוש הסמנטי מקבלים ממוצע 0.

**כלל הלו"ז הקשיח בלי Google**
- להוציא מ-`app/queries/check_volunteer_schedule.py` את `_slot_in_availability` ו-`_overlaps_slot` למודול משותף `app/services/schedule_rules.py`.
- `SearchVolunteers`: פילטר אופציונלי `end_time`. כשיש `date` + `start_time` + `end_time`: החלון כולו בתוך הזמינות, ואין חפיפה עם משימה מאושרת (`RequestRepository.list_approved_for_volunteer_on`). בלי `end_time` ההתנהגות הנוכחית נשמרת.
- MCP `search_volunteers`: `start_time` מוחלף ב-`timeslot` (`HH:MM-HH:MM`), שמועבר כ-`start_time` + `end_time`.
- `check_volunteer_schedule` לא משתנה (בודק שוב בזול, ואז Google).
- בדיקות: About Me בהרשמה/עדכון; חלון חלקי נדחה; חפיפה מסוננת; תאימות לאחור של ה-REST.

## מבנה: כל מה ששייך לסוכן ב-`backend/agent/`
```text
backend/agent/
  mcp_server.py, maps_client.py     (קיימים)
  constants.py                      כל המספרים הקבועים
  ollama_client.py                  embed(text) מול Ollama /api/embed, מודל bge-m3
  rag/vector_store.py               Supabase + pgvector
  rag/indexer.py                    אינדוקס לפי אירועי Domain
  matching/pipeline.py              שלבים 1-5 (קוד דטרמיניסטי)
  matching/ranker.py                ה-Deep Agent והפרומפט (שלב 6) + בדיקת JSON
  worker.py                         התהליך הנפרד: אינדוקס + בקשות התאמה
  scripts/reindex_all.py, scripts/seed_demo.py
```
**כל מספר קבוע הוא קבוע בשם**, ב-`agent/constants.py`:
```python
EMBEDDING_MODEL = "bge-m3"
EMBEDDING_DIMENSIONS = 1024
SEMANTIC_ROUNDS = 3              # סבבי חיפוש סמנטי
VECTORS_PER_ROUND = 20           # כמה פריטים כל סבב מחזיר
LLM_CANDIDATES = 7               # כמה מתנדבים נשלחים ל-LLM
MAX_RESULTS = 6                  # כמה מתנדבים חוזרים ללקוח
MAX_LLM_EXCLUSIONS = 1           # כמה ה-LLM רשאי לפסול
EVIDENCE_PER_VOLUNTEER = 3       # כמה פריטים מובילים לכל מתנדב
NO_VECTORS_AVERAGE = 0.0         # ממוצע למתנדב בלי פריטים
WORKER_POLL_SECONDS = 5
```
בפרונט: `INITIAL_RESULTS_SHOWN = 3` ו-`MATCHING_POLL_MS` ב-`frontend/src/utils/matching.js`.

`backend/app/` לא מייבא כלום מ-`agent/`. הכיוון הפוך בלבד: הסוכן משתמש ב-repositories וב-queries של `app` (כמו `mcp_server.py`). ה-LLM עצמו ניגש לנתונים רק דרך ה-tools.

## שלב 3: RAG (בראנץ `rag`)
- `agent/ollama_client.py`, ו-`agent/rag/vector_store.py`:
  - `upsert(entry_id, volunteer_id, type, category, content, embedding)`
  - `search(query_vec, candidate_ids, exclude_ids, limit=VECTORS_PER_ROUND)` → id, volunteer_id, type, category, content, score
  - `scores_for(query_vec, volunteer_ids)` → כל הפריטים של המתנדבים, עם ציון
- **אינדוקס דרך Event Sourcing** (`agent/rag/indexer.py`), בלי לגעת בקוד של `app`:
  - הסוכן קורא אירועים חדשים מטבלת `domain_events` לפי מצביע (מזהה האירוע האחרון שעובד), שנשמר בטבלה `index_cursor` ב-Supabase.
  - `UserRegistered` / `UserProfileUpdated` עם About Me → `vol-{id}-about` (מחליף).
  - `VolunteerRequestCompleted` → קורא את הבקשה דרך `RequestRepository` → `vol-{id}-task-{request_id}`, טקסט: קטגוריה + תיאור.
  - כישלון (Ollama/Supabase לא זמינים): המצביע לא מתקדם, ומנסים שוב בסבב הבא. השמירה של המשתמש לא מושפעת.
- `agent/scripts/reindex_all.py`; `agent/scripts/seed_demo.py`: כמה עשרות מתנדבים מגוונים עם About Me ומשימות שהושלמו (נכנסים דרך ה-commands, ולכן יוצרים אירועים).
- בדיקות עם embedder ו-store מזויפים.

## שלב 4: הסוכן (בראנץ `agent`)
**4א. בקשות התאמה ב-backend (CQRS + Event Sourcing)**
- מודל `MatchingRequest`: `id`, `client_id`, `category`, `description`, `date`, `start_time`, `duration`, `radius_km`, `status` (`QUEUED`/`PROCESSING`/`DONE`/`FAILED`), `result` (JSON), `error`, זמנים. עמודות דרך `app/persistence/schema.py`.
- `CreateMatchingRequest` (command) → `POST /api/matching` מחזיר `id`; אירוע `MatchingRequested`.
- `GetMatchingRequest` (query) → `GET /api/matching/{id}`, רק לבעלים.
- תפיסה אטומית `QUEUED → PROCESSING` בעדכון מותנה, כמו `RequestRepository.transition_status`.

**4ב. תהליך הסוכן `backend/agent/worker.py`** (תהליך נפרד; בכל סבב: אינדוקס אירועים חדשים, ואז בקשות `QUEUED`. שלבים 1-5 ב-`agent/matching/pipeline.py`, שלבים 6-7 ב-`agent/matching/ranker.py`):
```text
1. search_volunteers (MCP) עם category, date, timeslot, radius_km
   → candidates (כוללים כבר זמינות + אין חפיפה). ריק → DONE, "לא נמצאו התאמות"
2. q = embed(description); volunteers = {id: [] for id in candidates}
   SEMANTIC_ROUNDS סבבים: rows = search(q, candidates, exclude=ids שכבר נאספו, limit=VECTORS_PER_ROUND)
            משייכים כל פריט למתנדב; סבב שלא החזיר כלום → יציאה מוקדמת
   מיון לפי ממוצע ציונים; בלי פריטים → NO_VECTORS_AVERAGE
3+4. יורדים ברשימה הממוינת ובודקים check_volunteer_schedule (MCP, Google), ובאותו מעבר מסירים מתנדבים בלי פריטים:
   - מתנדב עם פריטים → נבדק ב-Google
   - מתנדב בלי פריטים → מדלגים עליו, אלא אם בלעדיו לא יגיעו ל-LLM_CANDIDATES שעברו
     (כלומר נשארו ברשימה פחות מועמדים ממה שחסר); אז הוא נבדק ב-Google כמו כולם
   - עוצרים כשיש LLM_CANDIDATES שעברו, או בסוף הרשימה
   (בלי date/timeslot: אותו סדר והסרה, בלי Google). אף אחד לא עבר → DONE, "לא נמצאו התאמות"
5. לכל אחד מהנבחרים: EVIDENCE_PER_VOLUNTEER הפריטים הטובים + ציוני שאר המשימות (scores_for) + About Me + פרופיל + תוצאת הלו"ז
6. Deep Agent (deepagents + Claude, Tavily דרך MCP): מדרג ומחזיר score והסבר לכל אחד;
   פוסל לכל היותר MAX_LLM_EXCLUSIONS, ורק אם אחרי הפסילה נשארים לפחות MAX_RESULTS. בפועל: קיבל 7 → פוסל אחד ומחזיר 6;
   קיבל N < 7 → מחזיר את כל N, בלי פסילה.
   הפרומפט כולל את הקריטריונים (רלוונטיות, כמות ראיות, נסיעה, הוגנות למתנדב חדש) ואת כלל הפרטיות
7. בדיקת JSON: מזהים רק מאלה שנשלחו, בלי כפילויות; מספר התוצאות = 6 אם נשלחו 7, אחרת = N
   → DONE + result; חריגה → FAILED + error; אירוע MatchingCompleted
```
- חיבור ל-MCP עם ה-client של חבילת `mcp` (השרת המקומי ב-stdio, ו-Tavily ב-HTTP). `langchain-mcp-adapters` לא בשימוש, כי הוא דורש `mcp` מתחת לגרסה 2.
- בדיקות עם MCP, embedder ו-LLM מזויפים: 3 סבבים והחרגה; יציאה מוקדמת; ממוצע 0; מתנדב בלי פריטים לא נשלח ל-Google כשיש מספיק אחרים, ונבדק כשחסרים; עצירה ב-7; LLM שפוסל יותר מאחד או פוסל כשקיבל פחות מ-7 נדחה; פחות מ-7 מועמדים; רשימה ריקה; מזהה מומצא מה-LLM; שתי בקשות במקביל לא נתפסות פעמיים.

## שלב 5: פרונט ההתאמה (בראנץ `matching-ui`)
- `SearchPage.jsx`: שדה תיאור הבקשה; שליחה ל-`POST /api/matching`; polling על `GET /api/matching/{id}`; מצב טעינה/שגיאה; `INITIAL_RESULTS_SHOWN` מתנדבים + **Show More**; ציון והסבר; "שלח בקשה" מתוצאה (קיים `RequestPage.jsx`).
- `services/matchingService.js`.

## שלב 6: דרישה 4.3 (טבלה)
- תוצאות הסוכן מוצגות בטבלה עם רמת ההתאמה של כל מתנדב: ציון 0-100, פס ותווית (High / Good / Partial). במסך צר כל שורה הופכת לכרטיס.

## שלב 7: עיצוב
- שפה עיצובית אחידה ב-`index.css` (משתנים לצבעים, טיפוגרפיה, מרווחים), header וניווט לפי תפקיד, מצבי טעינה/ריק/שגיאה בכל דף, מובייל.

## שלב 8: סיום
- הרצה מקצה לקצה: backend, frontend, Ollama, worker; README עם הוראות הרצה; הכנה להגנה.

---

## Verification
- כל שלב: `.\.venv\Scripts\python.exe -m pytest -q` ב-`backend` עובר.
- שלב 0: קומיט ה-revert קיים; אין `get_volunteer_details`/`get_volunteer_history` בקוד ובתיעוד.
- שלב 2: `mcp dev agent/mcp_server.py` → `search_volunteers` עם `timeslot` מסנן מתנדב עם משימה חופפת.
- שלב 3: seed, הרצת `worker.py` (אינדוקס האירועים), ושאילתת `search` ידנית מחזירה פריטים עם `volunteer_id`; עדכון About Me מוחלף בסבב הבא.
- שלב 4: יצירת בקשת התאמה, הרצת `worker.py`, `GET /api/matching/{id}` מחזיר עד 6 עם הסברים.
- שלב 5: בדפדפן: חיפוש → טעינה → 3 + Show More → שליחת בקשה.
