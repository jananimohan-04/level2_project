# M7 AI Chat Application — Full Project Documentation

**Project:** AI Chat Application (Django + AI + RAG)
**Author:** Janani Mohan
**Purpose:** M7 Corporation Technical Assessment

**🔗 GitHub repository:** https://github.com/jananimohan-04/level2_project
**🎥 Demo video:** https://drive.google.com/file/d/1q8X2YuHlTiwPLRq30AF2_PtM1Z9xeTBV/view?usp=sharing

This document explains **what the project is**, **how it is built**, and — for every
major technology and design choice — **why it was chosen**. It is meant to be read
alongside the code and used as the reference for the demo video.

---

## 1. What the project is

A **production-style AI chat application** where a user asks questions in plain
English about two things:

1. **Donor data** — e.g. *"Show me inactive donors"*, *"Export donor data as CSV"*.
2. **Gmail emails** — e.g. *"Show today's emails"*, *"Show two escalation emails"*.

The chatbot:
- **Retrieves** the relevant data from a **relational (SQL) database** and/or from a
  **RAG vector store**,
- **Generates** a natural-language answer with an **LLM**,
- **Streams** the answer back **in real time over a WebSocket**,
- **Remembers** the conversation (history survives page refresh).

Everything maps directly to the six functional requirements in the assessment
(backend, real-time chat, RAG, donor DB, Gmail, donor analytics).

---

## 2. Technology choices — and why

| Layer | Technology | Why this one |
|---|---|---|
| Web framework | **Django 5** | Required by the assessment. Batteries-included: ORM, auth, admin, migrations — lets us focus on features, not plumbing. |
| API | **Django REST Framework (DRF)** | Required. Gives clean serializers, viewsets, token/session auth, and a browsable API for testing. |
| Real-time | **Django Channels + Daphne (ASGI)** | Required for WebSockets. Channels is the standard way to add async/WebSocket support to Django without abandoning the sync ORM. |
| Database | **SQLite** (Postgres/MySQL ready) | Assessment allows any of the three. SQLite needs **zero setup** so a grader can clone and run instantly; a one-line `DATABASE_URL` switches to Postgres/MySQL for production. |
| ORM / SQL | **Django ORM** | The ORM **generates real SQL** against the database. It is the correct, safe (parameterised, injection-proof) way to use SQL in Django and satisfies "clean architecture". |
| Vector search (RAG) | **FAISS** (NumPy fallback) | Assessment lists FAISS/Chroma/PgVector. FAISS is the fastest, most widely used similarity-search library and runs locally with no server. A NumPy brute-force fallback keeps retrieval working even if FAISS can't load. |
| Embeddings | **sentence-transformers** (`all-MiniLM-L6-v2`) | Produces **real semantic embeddings**, runs **locally, free, no API key**. Ideal for an assessment that must be cheap and reproducible. |
| LLM | **Google Gemini** (`gemini-flash-latest`) | Real cloud AI with a **free tier**. Chosen for zero cost + genuine generation. OpenAI and Anthropic are also supported by switching one env var. |
| Gmail | **Google OAuth 2.0 + Gmail API** | Required. Read-only scope, per-user token storage, with a realistic **mock inbox fallback** so the app always demos even before OAuth is connected. |
| Config | **python-dotenv (`.env`)** | Required ("use environment variables"). Keeps every secret/toggle out of the code. |
| Fake data | **Faker** | Generates realistic donor names/emails; seeded for reproducible demos. |

### The single most important design principle: **graceful degradation**

Every external dependency has a working fallback:
- No LLM key → grounded **mock LLM** (still exercises the full streaming pipeline).
- No embedding model → deterministic **mock embeddings**.
- FAISS won't import → **NumPy** brute-force search.
- Gmail not connected → **mock inbox**.

**Why:** the app can **never hard-fail in a demo**. A grader can `git clone` and see
every feature working in seconds, then drop in real keys to upgrade to real
providers — with **no code changes**.

---

## 3. Architecture

```
config/            project config — settings, urls, asgi (HTTP + WS), wsgi
apps/
  accounts/        authentication (DRF token + Django session)
  donors/          Donor + Donation models, analytics engine, CSV export, seeder
  gmailbox/        Gmail OAuth + Gmail API + mock inbox, unified email service
  chat/            WebSocket consumer, orchestrator (intent→data→RAG→LLM), history
  rag/             FAISS vector store + RAG pipeline (index / retrieve)
  ai/              pluggable LLM + embedding providers (gemini | openai | anthropic | mock)
templates/         login + chat page shells
static/            css + vanilla-JS WebSocket client
docs/              API docs, this documentation, screenshots, demo script
```

**Why this layout:** each Django app owns one concern (single-responsibility).
Cross-cutting AI concerns live in `apps/ai` and `apps/rag` so any app can reuse
them. This is what the assessment means by "clean architecture".

### High-level system flow

```
                          User
                            │
                            ▼
        Browser UI (Django template + vanilla-JS WebSocket client)
                            │  HTTP (REST)  +  WebSocket (chat)
                            ▼
                     Django Backend (ASGI / Daphne)
                            │
     ┌──────────────┬───────┼────────────┬──────────────────┐
     ▼              ▼       ▼            ▼                  ▼
 Donor DB      Gmail API   FAISS      Gemini AI        Auth
 (SQLite,      (OAuth,     (RAG       (LLM,            (token +
  via ORM)     read-only)  vectors)   streaming)        session)
     └──────────────┴───────┼────────────┴──────────────────┘
                            ▼
                Grounded, source-aware answer
                            │  streamed live over WebSocket
                            ▼
                          User

Note: the frontend is a Django-rendered page with a vanilla-JavaScript
WebSocket client — not React. This keeps the stack pure-Django and
dependency-light, as the assessment centres on Django.
```

### Request flow for a chat message

```
Browser ──WS──▶ ChatConsumer ──▶ Orchestrator
                                   │ 1. detect intent (donor / gmail / rag)
                                   │ 2. fetch structured data (analytics / gmail)
                                   │    + RAG retrieve (FAISS top-k)
                                   │ 3. build grounded prompt (DATA + SOURCES)
                                   └▶ LLM.stream() ──chunks──▶ Browser (live)
                                      persist history ◀─────────┘
```

### Authentication flow

```
Register / Login  ──▶  Django Session (cookie)  +  DRF Token
                            │                          │
                            ▼                          ▼
                    WebSocket auth               REST API auth
                 (cookie sent on WS           (Authorization:
                   handshake)                   Token <key>)
                            │
                            ▼
                    Access chat + APIs
                            │
                            ▼
                         Logout (session + token invalidated)
```

**Note:** authentication uses **Django session + DRF token** (not JWT). The
session cookie is what authenticates the WebSocket; the token is convenient for
REST clients. One login enables both.

---

## 4. Component-by-component (what + why)

### 4.1 Backend & Authentication — `apps/accounts`
- **What:** `register`, `login`, `logout`, `me` endpoints. Login issues **both** a DRF
  **token** and a Django **session** cookie.
- **Why two schemes:** the REST API is convenient with a **token** (`Authorization:
  Token ...`); the **WebSocket** authenticates via the **session cookie**, because
  browsers automatically send cookies on the WS handshake. Supporting both means one
  login works everywhere.
- **File:** [apps/accounts/views.py](../apps/accounts/views.py)

### 4.2 Donor database — `apps/donors/models.py`
- **What:** two SQL tables:
  - `Donor` — the assessment's row (UQID, name, donation/service dates, status,
    feedback, rating) plus a denormalised "latest donation" snapshot.
  - `Donation` — one row **per donation event**, linked to `Donor` by a foreign key.
- **Why a separate `Donation` table:** the "inactive donor" rule compares **last
  month vs this month**. That needs the **history** of donations, not just the latest
  one. A child table with a foreign key is the correct relational way to model
  one-donor-to-many-donations. The denormalised snapshot on `Donor` keeps list views
  fast.
- **Why indexes** on `status` and `donation_date`: these are the columns the
  analytics queries filter on — indexing them keeps queries fast at 500+ rows.

### 4.3 Fake data — `apps/donors/management/commands/seed_donors.py`
- **What:** generates 500+ donors across the **previous ~3 months** (90-day window),
  1–4 donation events each, weighted feedback, and guarantees a few "today"
  donations for the demo. Deterministic via `--seed`.
- **Why a management command:** it's the idiomatic Django way to ship a data
  generator, and the assessment explicitly requires a "fake data generation script".
- **Run:** `python manage.py seed_donors --count 500`

### 4.4 Donor analytics — `apps/donors/analytics.py`
- **What:** one function per business question, each returning a uniform
  `AnalyticsResult` (title, rows, summary, count).
- **The inactive-donor definition (per the assessment):**
  > donated during the **previous** calendar month but **not** during the **current** month.

  Implemented as SQL through the ORM:
  1. `SELECT donor_id FROM donation WHERE donation_date` in **last month**
  2. `SELECT donor_id FROM donation WHERE donation_date` in **this month**
  3. inactive = set(1) − set(2), then fetch those donors.
- **Why compute it this way:** it exactly matches the assessment's definition and is
  provably correct because it uses the donation history, not the coarse `status` flag.
- **CSV export:** `export_csv()` streams the same rows as `text/csv`.
- **Files:** [analytics.py](../apps/donors/analytics.py), API in [views.py](../apps/donors/views.py)

### 4.5 RAG pipeline — `apps/rag`
- **What:**
  1. `index_donors()` turns each donor into a natural-language "document"
     (`Donor.as_document()`), **embeds** them, and builds a **FAISS** index with
     metadata (UQID = the source).
  2. `retrieve(query)` embeds the question and returns the **top-k** most similar
     donor documents **with a relevance score and source UQID**.
- **Why RAG:** the assessment requires "retrieve relevant information **before**
  generating AI responses" and "source-aware responses". RAG grounds the LLM in real
  records and lets us **cite the donor UQID** behind each answer, preventing
  hallucination.
- **Why cosine similarity via `IndexFlatIP` + L2-normalised vectors:** normalising the
  vectors makes inner-product equal cosine similarity — the standard, correct metric
  for sentence embeddings.
- **Files:** [pipeline.py](../apps/rag/pipeline.py), [store.py](../apps/rag/store.py)

### 4.6 Real-time chat — `apps/chat`
- **What:** `ChatConsumer` (Django Channels WebSocket) that:
  - **authenticates** via the session (closes code `4401` if not logged in),
  - **streams** the answer **one chunk at a time** as the LLM produces it,
  - **persists** every message (`Conversation`/`Message` tables),
  - **re-sends history on connect** so a page refresh restores the chat.
- **Why stream chunk-by-chunk across the sync/async boundary:** the LLM/ORM work is
  synchronous; the WebSocket is async. The consumer pulls the generator **one token at
  a time** (`sync_to_async`) so each token reaches the browser the instant it's
  produced — **genuine real-time streaming**, not buffering the whole answer first.
- **Why persist history:** satisfies "maintain chat history" and "reconnect after
  refresh" — on reconnect the consumer replays the stored messages.
- **Multi-user:** conversations are scoped by `user` foreign key, so every user only
  sees their own chats.
- **Files:** [consumers.py](../apps/chat/consumers.py), [orchestrator.py](../apps/chat/orchestrator.py), [models.py](../apps/chat/models.py)

### 4.7 The orchestrator — `apps/chat/orchestrator.py`
- **What:** the brain that turns a question into a grounded answer:
  1. **Detect intent** with simple, explainable regex rules → donor / gmail / rag.
  2. **Fetch data:** run the matching analytics function, or the Gmail query, or a
     RAG retrieval.
  3. **Build a prompt** with `DATA:` and `SOURCES:` blocks + the question.
  4. **Stream** the LLM's answer and emit structured **metadata** (rows, sources) for
     the UI to render tables/citations.
- **Why rule-based intent detection (not an LLM classifier):** it's **fast,
  deterministic, explainable, and free** — you can read exactly why a question routed
  to a given handler. For a fixed set of business questions this is more reliable than
  asking an LLM to classify.
- **Design note:** the per-row account `status` flag is intentionally **not** sent to
  the LLM for analytics answers, because it uses a different rule than the analytics
  query and would otherwise make the model contradict the authoritative summary. The
  structured `rows` still carry it for the UI table.

### 4.8 Gmail integration — `apps/gmailbox`
- **What:** a unified `BaseEmailService` with all six required queries (today, latest
  3, escalations, unread, summarise, search). Two backends behind one interface:
  - `GmailService` — real **Gmail API** using OAuth credentials.
  - `MockEmailService` — a realistic fake inbox.
- **Why one interface, two backends:** the six query methods are written **once** on
  the base class and work identically whether the data comes from real Gmail or the
  mock. `GmailService.for_user()` returns the real service **only if** `GMAIL_ENABLED`
  and the user has connected; otherwise the mock — so the app always works.
- **Why read-only scope (`gmail.readonly`):** the chatbot only **analyses** emails; it
  never sends or deletes. Least-privilege is safer and easier to get user consent for.
- **Files:** [service.py](../apps/gmailbox/service.py), [oauth.py](../apps/gmailbox/oauth.py)

### 4.9 Pluggable AI providers — `apps/ai`
- **What:** `get_llm()` and `get_embedder()` factories that pick a provider from
  `.env` and **fall back to mock** if a real one is unavailable.
- **Why the factory + fallback pattern:** you can switch Gemini ⇄ OpenAI ⇄ Anthropic
  (or embeddings ⇄ mock) by changing **one environment variable**, with no code
  changes. This is what makes the whole app "real by config, safe by default".
- **Files:** [llm.py](../apps/ai/llm.py), [embeddings.py](../apps/ai/embeddings.py)

---

## 5. Requirement → implementation map

| Requirement | Done in | How |
|---|---|---|
| Django + DRF | whole project | Django 5 + DRF |
| Login & auth | `apps/accounts` | Token + session |
| `.env` config | `config/settings.py` | python-dotenv |
| Clean architecture | `apps/*` layout | one concern per app |
| Exceptions & logging | throughout | `try/except` + `LOGGING` config |
| Channels / WebSockets | `apps/chat/consumers.py` | Daphne ASGI |
| Stream responses | `consumers.py` + `llm.stream()` | chunk-by-chunk |
| Chat history | `apps/chat/models.py` | `Conversation`/`Message` |
| Multi-user | `Conversation.user` FK | per-user scoping |
| Reconnect after refresh | `consumers.connect()` | replays history |
| RAG (FAISS) | `apps/rag` | FAISS + top-k |
| Embeddings | `apps/ai/embeddings.py` | sentence-transformers |
| Store vectors | `apps/rag/store.py` | FAISS index + metadata |
| Source-aware answers | `pipeline.format_sources` | UQID citations |
| Relational DB, 500+ donors, 3 months | `apps/donors` | SQLite + seeder |
| Gmail OAuth + 6 queries | `apps/gmailbox` | Gmail API + mock |
| 6 donor analytics + CSV | `apps/donors/analytics.py` | ORM SQL queries |

---

## 6. How to run

```bash
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install -r requirements.txt
copy .env.example .env                               # then add your keys
python manage.py migrate
python manage.py create_demo_user                    # demo / demo12345
python manage.py seed_donors --count 500
python manage.py build_index
python manage.py runserver                           # Daphne ASGI (WebSockets)
```
Open http://localhost:8000/ and log in with `demo` / `demo12345`.

**Real providers (all free):** add a Gemini key (https://aistudio.google.com/app/apikey)
as `GEMINI_API_KEY`; embeddings run locally with no key; for real Gmail add a Google
OAuth client (`GOOGLE_CLIENT_ID`/`SECRET`) and connect in the UI.

---

## 7. Database & SQL usage

The application uses the **Django ORM** to interact with the **SQLite** relational
database. **Django automatically converts every ORM query into a real SQL
statement** (parameterised, so it is safe from SQL injection). All donor analytics —
inactive donors, poor-feedback donors, today's donations, recent donors, and the
"paid last month but not this month" report — are generated by **SQL queries executed
through the ORM**.

**Tables** (created by migrations as real `CREATE TABLE` statements):
- `donors_donor` — one row per donor.
- `donors_donation` — one row per donation event, `FOREIGN KEY (donor_id)` → `donors_donor`.
- plus `chat_conversation`, `chat_message`, `auth_user`, and Django's built-in tables.

**Example — the actual SQL the ORM generates for the inactive-donor query:**
```sql
-- 1) donors who donated LAST month
SELECT donor_id FROM donors_donation
 WHERE donation_date >= '2026-06-01' AND donation_date <= '2026-06-30';
-- 2) donors who donated THIS month
SELECT donor_id FROM donors_donation
 WHERE donation_date >= '2026-07-01';
-- 3) inactive = in (1) but not in (2)
SELECT * FROM donors_donor WHERE id IN (3, 5, 6, 9, ...);
```

**See the SQL yourself:**
```bash
# Print the SQL for any query
python manage.py shell -c "from apps.donors.models import Donor; print(str(Donor.objects.filter(status='Active').query))"

# Or query the database directly with raw SQL
sqlite3 db.sqlite3 "SELECT COUNT(*) FROM donors_donor;"
```
To watch every SQL query as the app runs, enable the `django.db.backends` logger at
`DEBUG` in `config/settings.py`.

---

## 8. Testing & verification

The project was verified end-to-end. All checks below passed:

| Area | Verified |
|---|---|
| Login & authentication | ✅ register / login / logout / token + session |
| Chat functionality | ✅ send message, receive streamed answer |
| WebSocket communication | ✅ connect, stream chunks, `history` frame on connect, `4401` on unauth |
| Donor analytics | ✅ all 6 queries (inactive = 223, poor feedback = 84, etc.) |
| CSV export | ✅ analytics result downloads as `text/csv` |
| RAG retrieval | ✅ semantic query returns top-k donors with cosine scores + UQID sources |
| Real embeddings | ✅ sentence-transformers, 384-dim vectors, FAISS index of 500 docs |
| Real LLM | ✅ Google Gemini streams a live response |
| Gmail integration | ✅ all 6 queries (mock + real OAuth backend) |
| Reconnect after refresh | ✅ history replayed on reconnect |
| Django system check | ✅ `python manage.py check` → 0 issues |

Unit tests live in [apps/donors/tests.py](../apps/donors/tests.py) and
[apps/chat/tests.py](../apps/chat/tests.py); run them with `python manage.py test`.

---

## 9. Future enhancements

Natural next steps if this were taken to production:
- **PostgreSQL / PgVector** — swap SQLite for Postgres (already supported via
  `DATABASE_URL`) and move the RAG index into PgVector for a single datastore.
- **Redis channel layer** — replace the in-memory Channels layer to scale WebSockets
  across multiple server processes.
- **Admin analytics dashboard** — charts for donation trends, feedback distribution.
- **Email reply support** — extend the Gmail scope so the chatbot can draft/send
  replies (currently read-only by design).
- **Multi-language chatbot** — detect and answer in the user's language.
- **Voice input** — speech-to-text for hands-free queries.
- **Docker deployment** — containerise app + Postgres + Redis for one-command deploy.
- **CI pipeline** — run the test suite automatically on every push.

---

## 10. Summary

The project fulfils **every** functional requirement using the exact stack the
assessment asks for (Django, DRF, Channels, RAG/FAISS, relational DB, Gmail OAuth),
built on a **clean, layered architecture** with **real, free** AI providers and a
**graceful-degradation** safety net so it always runs. Each decision above was made to
balance three goals: **meet the requirement exactly**, **keep cost at zero**, and
**stay reliably demonstrable**.
