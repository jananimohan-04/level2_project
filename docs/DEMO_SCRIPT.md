# Demo Video Script (3–5 minutes)

A tight walkthrough hitting every assessment requirement. Timings are guides.

## 0:00 — Intro (20s)
> "This is the M7 AI Chat Application — a Django app that answers natural-language
> questions about donor data and Gmail, using a RAG pipeline and real-time
> WebSocket streaming. It runs with zero API keys thanks to pluggable providers."

Show the repo tree briefly, then the running app.

## 0:20 — Setup recap (25s)
Show the terminal (or narrate over the README):
```
python manage.py migrate
python manage.py create_demo_user
python manage.py seed_donors --count 500
python manage.py build_index
python manage.py runserver
```
> "500 fake donors across the last three months, plus a FAISS vector index."

## 0:45 — Auth (20s)
- Open `http://localhost:8000/`, land on the login screen.
- Log in as `demo / demo12345`.
- (Optional) show the **Create account** tab to prove registration works.

## 1:05 — Real-time streaming chat (35s)
- Click **Inactive donors**.
- Point out the answer **streaming token-by-token**, then the **table** of
  donors and the **⬇ Export as CSV** link.
- Click the CSV link → show the downloaded file.
> "Inactive = donated last month but not this month, exactly per the spec."

## 1:40 — Donor analytics tour (45s)
Fire these quick actions, narrating each:
- **Recent donors**, **Paid last month not this**, **Today's donations**,
  **Poor feedback**.
> "Each maps a natural-language question to a database query and returns
> structured, source-attributed results."

## 2:25 — Gmail (45s)
- **Today's emails**, **Latest 3 emails**, **Escalations** (highlight the red
  *escalation* tags), **Unread**, **Summarize today**.
- Type `Search emails from Priya`.
> "Gmail runs on a realistic mock inbox by default; with Google OAuth
> credentials in .env, the exact same interface talks to a real inbox — I'll
> show the Connect Gmail button."
- Click **Connect Gmail** to show the OAuth entry point (or the mock notice).

## 3:10 — RAG semantic search (30s)
- Type: `Which donors have excellent feedback and high ratings?`
- Point out the **source badges** (donor UQIDs with relevance scores) under the
  answer.
> "This goes through the FAISS RAG pipeline — embed the query, retrieve the
> top-k donor documents, and ground the answer in those sources."

## 3:40 — Reconnect / persistence (20s)
- **Refresh the page.**
- Show that the connection indicator returns to **connected** and the **chat
  history reloads automatically**.
> "History is persisted and the WebSocket auto-reconnects after a refresh."

## 4:00 — Architecture wrap (30s)
Show `docs/API.md` or the app tree.
> "Clean Django architecture: separate apps for accounts, donors, gmail, chat,
> rag, and a pluggable AI layer. DRF for REST, Channels for WebSockets, FAISS
> for vectors, environment-driven config, and graceful fallbacks throughout.
> Thanks for watching."

---

### Tips
- Record at 1280×720 or larger; the dark UI reads well on screen.
- Have the CSV download and one email expanded ready to show.
- If demoing real Gmail, pre-authorise before recording to avoid consent delays.
