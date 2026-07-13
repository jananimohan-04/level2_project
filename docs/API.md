# API Documentation — M7 AI Chat Application

Base URL (dev): `http://localhost:8000`

Authentication: most endpoints require an authenticated user. Two schemes are
accepted:

- **Token** — send `Authorization: Token <token>` (returned by login/register).
- **Session** — a `sessionid` cookie (set on login); this is what the WebSocket
  uses.

All request/response bodies are JSON unless noted.

---

## 1. Authentication — `/api/auth/`

### `POST /api/auth/register/`
Create a user and receive a token.

```json
// request
{ "username": "alice", "email": "alice@x.com", "password": "s3cret-pass" }
// 201
{ "token": "3abc39ce...", "user": { "id": 2, "username": "alice", "email": "alice@x.com" } }
```

### `POST /api/auth/login/`
Authenticate; returns token and sets the session cookie.

```json
// request
{ "username": "demo", "password": "demo12345" }
// 200
{ "token": "3abc39ce...", "user": { "id": 1, "username": "demo", "email": "demo@m7corp.example" } }
// 401
{ "error": "Invalid credentials." }
```

### `POST /api/auth/logout/`  *(auth required)*
Ends the session. `{ "detail": "Logged out." }`

### `GET /api/auth/me/`  *(auth required)*
Returns the current user. `{ "id": 1, "username": "demo", "email": "..." }`

---

## 2. Donors — `/api/donors/`  *(auth required)*

### `GET /api/donors/`
Paginated donor list (page size 25).

```json
{ "count": 500, "next": "...page=2", "previous": null,
  "results": [ { "uqid": "DNR1001", "name": "...", "status": "Active",
                 "feedback": "Excellent", "rating": 5,
                 "donation_date": "2026-06-30", "service_date": "2026-07-03",
                 "donations": [ { "amount": "1000.00", "donation_date": "..." } ] } ] }
```

### `GET /api/donors/{id}/`
Single donor with full donation history.

### `GET /api/donors/analytics/?q=<query>`
Run a named analytics query. `q` is one of:

| `q` | Meaning |
|---|---|
| `inactive` | Donated **last month** but **not this month** (assessment definition) |
| `paid_last_month_not_this` | Alias of `inactive`, phrased for that question |
| `recent` | Donated in the last 7 days |
| `today` | Donations recorded today |
| `poor_feedback` | Feedback is *Poor* or *No Follow-up* |
| `all` | All donors |
| `status_breakdown` | Active vs inactive counts |

```json
// GET /api/donors/analytics/?q=inactive
{ "query": "inactive",
  "title": "Inactive donors (gave last month, not this month)",
  "summary": "223 donor(s) donated in June 2026 but have not donated so far in July 2026.",
  "count": 223,
  "rows": [ { "uqid": "DNR1009", "name": "Shane Henderson", "status": "Active",
              "feedback": "Excellent", "rating": 5, "donation_date": "2026-06-30",
              "service_date": "2026-07-03", "email": "..." } ] }
```

### `GET /api/donors/export/?q=<query>`
Download the analytics result as **CSV** (`Content-Type: text/csv`).
Columns: `uqid,name,email,status,feedback,rating,donation_date,service_date`.

```bash
curl -H "Authorization: Token <TOKEN>" \
     "http://localhost:8000/api/donors/export/?q=inactive" -o inactive.csv
```

---

## 3. Gmail — `/api/gmail/`  *(auth required)*

When `GMAIL_ENABLED=False` (default) or the user hasn't connected Google, these
serve a realistic **mock inbox**. Email objects are normalised to:

```json
{ "id": "m001", "sender": "Priya Devi <priya.devi@example.org>",
  "subject": "URGENT: Donation receipt not received",
  "snippet": "...", "body": "...", "date": "2026-07-13T08:05:00+00:00",
  "unread": true, "escalation": true, "labels": ["INBOX","IMPORTANT"] }
```

| Endpoint | Description |
|---|---|
| `GET /api/gmail/status/` | `{ enabled, backend: "mock"\|"gmail", connected }` |
| `GET /api/gmail/oauth/start/` | Returns `{ authorization_url }` (or a mock notice) |
| `GET /api/gmail/oauth/callback/` | OAuth redirect target; stores tokens, redirects to `/chat/` |
| `GET /api/gmail/today/` | Today's emails |
| `GET /api/gmail/latest/?n=3` | Latest *n* emails (default 3) |
| `GET /api/gmail/escalations/?n=2` | Escalation emails (flagged or keyword-detected) |
| `GET /api/gmail/unread/` | Unread emails |
| `GET /api/gmail/search/?q=<term>` | Search by **sender or subject** |
| `GET /api/gmail/summary/today/` | `{ count, unread, escalations, senders, subjects }` |

---

## 4. Chat history — `/api/chat/`  *(auth required)*

### `GET /api/chat/conversations/`
List the current user's conversations (id, title, timestamps).

### `GET /api/chat/conversations/{id}/`
Full conversation including all messages:

```json
{ "id": 1, "title": "Chat", "messages": [
    { "role": "user", "content": "Show me inactive donors", "metadata": {}, "created_at": "..." },
    { "role": "assistant", "content": "223 donor(s)...", "metadata": { "intent": "donor", "action": "inactive", "rows": [...], "csv_available": true }, "created_at": "..." } ] }
```

---

## 5. WebSocket — `ws://localhost:8000/ws/chat/`

Authenticated via the **session cookie** (log in over HTTP first). The socket
closes with code `4401` if unauthenticated.

### Client → Server

```json
{ "type": "message", "text": "Show me inactive donors", "conversation_id": null }
{ "type": "history" }   // request the latest conversation's history
```

### Server → Client (in order)

```json
{ "type": "history", "conversation_id": 1, "messages": [ ... ] }   // on connect
{ "type": "chunk", "delta": "223 " }                               // streamed repeatedly
{ "type": "meta", "intent": "donor", "action": "inactive",
  "title": "Inactive donors", "count": 223, "rows": [ ... ],
  "csv_available": true, "csv_query": "inactive" }
{ "type": "done", "conversation_id": 1, "message_id": 2 }
{ "type": "error", "detail": "..." }
```

**Metadata shapes by intent**

- `intent: "donor"` → `rows` (donor objects), `csv_available`, `csv_query`
- `intent: "gmail"` → `rows` (email objects) or `summary` (for summaries), `backend`
- `intent: "rag"` → `sources` — `[{ "source": "DNR1491", "score": 0.26 }]`

**Reconnection:** history is persisted, so reconnecting (e.g. after a page
refresh) immediately re-sends the `history` frame with the prior messages.

---

## Error handling

- `400` — bad request (unknown analytics query, missing search term, invalid JSON on WS)
- `401` — unauthenticated (HTTP) / socket close `4401` (WS)
- `500` — server error (logged under the `apps` logger; the response carries `{ "error": "..." }`)
