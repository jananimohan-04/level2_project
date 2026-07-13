# M7 AI Chat Application — Django + AI + RAG

A production-ready **AI Chat Application** that lets users ask natural-language
questions about **donor data** and **Gmail emails**. Answers are generated with a
**Retrieval-Augmented Generation (RAG)** pipeline over a relational database and
streamed in **real time over WebSockets**.

Built for the M7 Corporation technical assessment.

**🔗 GitHub:** https://github.com/jananimohan-04/level2_project
· **🎥 Demo video:** https://drive.google.com/file/d/1q8X2YuHlTiwPLRq30AF2_PtM1Z9xeTBV/view?usp=sharing

---

## ✨ Features at a glance

| Requirement | Implementation |
|---|---|
| **Backend** | Django 5 + Django REST Framework, clean layered architecture, `.env` config, structured logging, exception handling |
| **Auth** | Register / login / logout / me — DRF **token** + Django **session** (session powers WebSocket auth) |
| **Real-time chat** | **Django Channels** (Daphne/ASGI) WebSocket, **token-by-token streaming**, persisted history, multi-user, **auto-reconnect after refresh** |
| **RAG** | **FAISS** vector store, **real sentence-transformers embeddings** (local, free), top-k retrieval, **source-aware** responses (donor UQID citations) |
| **AI generation** | **Google Gemini** (free tier) real streamed responses — OpenAI / Anthropic also supported |
| **Donor DB** | SQLite (Postgres/MySQL ready), **500+ fake donors** across the last 3 months, individual donation events |
| **Gmail** | **Google OAuth 2.0** (read-only), real Gmail API (mock inbox fallback until you connect) |
| **Donor analytics** | Inactive / recent / paid-last-month-not-this / today's / poor-feedback / **CSV export** |

> **Real providers by default, all free:** generation via **Google Gemini**
> (free API key), embeddings via **sentence-transformers** running locally (no
> key, no cost), and **real Gmail** over Google OAuth. Add your Gemini key and
> Google OAuth client to `.env` (steps below) — no code changes.

---

## 🏗️ Architecture

```
config/            project config — settings, urls, asgi (HTTP + WS), wsgi
apps/
  accounts/        authentication (token + session)
  donors/          Donor + Donation models, analytics engine, CSV export, seeder
  gmailbox/        Gmail OAuth + Gmail API + mock inbox, unified email service
  chat/            WebSocket consumer, orchestrator (intent→data→RAG→LLM), history
  rag/             FAISS vector store + RAG pipeline (index / retrieve)
  ai/              pluggable LLM + embedding providers (mock | openai | anthropic)
templates/         login + chat page shells
static/            css + vanilla-JS WebSocket client
docs/              API documentation, screenshots, demo script
```

**Request flow for a chat message:**

```
Browser ──WS──▶ ChatConsumer ──▶ Orchestrator
                                   │ 1. detect intent (donor / gmail / rag)
                                   │ 2. fetch structured data (analytics/gmail)
                                   │    + RAG retrieve (FAISS top-k)
                                   │ 3. build grounded prompt (DATA + SOURCES)
                                   └▶ LLM.stream() ──chunks──▶ Browser (live)
                                      persist history ◀─────────┘
```

---

## 🚀 Quick start

### 1. Prerequisites
- Python **3.11+**
- (Optional) PostgreSQL/MySQL — SQLite works out of the box

### 2. Install

```bash
# from the project root
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
```

Then add your free credentials to `.env` (see [Real providers](#-real-providers-all-free) below):
a **Gemini API key** (free) and a **Google OAuth client** for Gmail.

### 3. Initialise the database + demo data

```bash
python manage.py migrate
python manage.py create_demo_user          # creates  demo / demo12345
python manage.py seed_donors --count 500   # 500+ donors, last 3 months
python manage.py build_index               # build the FAISS RAG index
```

Optionally create an admin account: `python manage.py createsuperuser`

### 4. Run

```bash
python manage.py runserver
```

Open **http://localhost:8000/** and log in with **`demo` / `demo12345`**.

> `runserver` automatically uses **Daphne (ASGI)** because `daphne` is first in
> `INSTALLED_APPS`, so WebSockets work with the standard command.

---

## 💬 Try these questions

**Donors**
- `Show me inactive donors`
- `Show recent donors`
- `Show donors who paid last month but not this month`
- `Show today's donations`
- `Show donors who gave poor feedback`
- `Export donor data as CSV` *(a download link appears under the answer)*

**Gmail**
- `Show today's emails`
- `Show the latest three emails`
- `Show two escalation emails`
- `Show unread emails`
- `Summarize today's emails`
- `Search emails from Priya`

**Semantic (RAG)**
- `Which donors have excellent feedback and high ratings?`

The quick-action buttons in the sidebar fire these for you.

---

## 🔌 Real providers (all free)

The project ships configured for **real** providers by default:

| Concern | Default (real, free) | How |
|---|---|---|
| AI generation | **Google Gemini** `gemini-1.5-flash` | free API key |
| Embeddings | **sentence-transformers** `all-MiniLM-L6-v2` | local, no key |
| Gmail | **Google OAuth 2.0** + Gmail API | free OAuth client |

### 1. Gemini API key (free)

1. Go to **https://aistudio.google.com/app/apikey** and create a key (free tier).
2. Put it in `.env`:
   ```ini
   LLM_PROVIDER=gemini
   GEMINI_API_KEY=AIza...
   ```
3. Restart the server — responses are now generated by real Gemini and streamed
   live over the WebSocket.

> Embeddings (sentence-transformers) run locally with **no key**. If you ever
> change the embedding provider/model, rebuild the index:
> `python manage.py build_index`.

### Alternative providers (optional)

```ini
# OpenAI                         # Anthropic Claude
LLM_PROVIDER=openai              LLM_PROVIDER=anthropic
OPENAI_API_KEY=sk-...            ANTHROPIC_API_KEY=...
# (uncomment openai in           # (uncomment anthropic in
#  requirements.txt first)       #  requirements.txt first)
```

### 2. Enabling real Gmail

1. Create a Google Cloud project → enable the **Gmail API**.
2. Create **OAuth 2.0 (Web application)** credentials with redirect URI
   `http://localhost:8000/api/gmail/oauth/callback/`.
3. In `.env`:
   ```ini
   GMAIL_ENABLED=True
   GOOGLE_CLIENT_ID=...
   GOOGLE_CLIENT_SECRET=...
   ```
4. Restart, click **Connect Gmail** in the sidebar, and complete consent.
   Until connected, the app transparently serves the **mock inbox**.

---

## 📚 Documentation

- **[API Documentation](docs/API.md)** — every REST + WebSocket endpoint with examples
- **[Demo Script](docs/DEMO_SCRIPT.md)** — a 3–5 minute walkthrough for the video
- **[Screenshots](docs/SCREENSHOTS.md)** — how to capture the required screenshots
- **Fake data generator** — [`apps/donors/management/commands/seed_donors.py`](apps/donors/management/commands/seed_donors.py)

---

## 🧪 Verification

The project was verified end-to-end (see `docs/API.md` for the exact calls):

- ✅ 500 donors seeded, 1,267 donation events, RAG index of 500 docs
- ✅ All 6 donor analytics queries + CSV export (223-row inactive export)
- ✅ All 7 Gmail queries (mock backend)
- ✅ Live WebSocket: 155-chunk streamed answer, structured metadata, persisted
      history restored on reconnect, unauthenticated sockets rejected

Run the checks yourself:

```bash
python manage.py runserver          # in one terminal
# analytics
curl -H "Authorization: Token <TOKEN>" \
     "http://localhost:8000/api/donors/analytics/?q=inactive"
```

---

## 🗄️ Using PostgreSQL instead of SQLite

Set `DATABASE_URL` in `.env`:

```ini
DATABASE_URL=postgres://user:password@localhost:5432/m7chat
```

Then `migrate`, `seed_donors`, `build_index` as above.

---

## 📁 Project layout details

- **Clean architecture** — each app owns its models, business logic, serializers,
  views, and URLs. Cross-cutting AI concerns live in `apps/ai` and `apps/rag`.
- **Config via environment** — all secrets/toggles in `.env`; nothing hard-coded.
- **Graceful degradation** — every external dependency (LLM, embeddings, FAISS,
  Gmail) has a working fallback so the app never hard-fails in a demo.
- **Logging** — structured console logging under the `apps` namespace.

---

## License

Provided for the M7 Corporation technical assessment.
