# Screenshots

Capture these into this folder (`docs/`) and they'll render below. Suggested
filenames are referenced by the image tags.

## Required screenshots

1. **Login screen** — `01-login.png`
   `http://localhost:8000/login/`

2. **Chat — donor analytics** — `02-inactive-donors.png`
   Ask *"Show me inactive donors"*; capture the streamed answer + donor table +
   the **Export as CSV** link.

3. **Chat — Gmail escalations** — `03-gmail-escalations.png`
   Ask *"Show two escalation emails"*; capture the red escalation tags.

4. **Chat — RAG sources** — `04-rag-sources.png`
   Ask *"Which donors have excellent feedback and high ratings?"*; capture the
   source badges (UQID + relevance score) under the answer.

5. **CSV export** — `05-csv.png`
   The downloaded `donors_inactive.csv` opened in a spreadsheet.

6. **Admin (optional)** — `06-admin.png`
   `http://localhost:8000/admin/` showing the Donor list (create a superuser
   first with `python manage.py createsuperuser`).

## Embeds

<!-- Uncomment once the files are added -->
<!--
### Login
![Login](01-login.png)

### Inactive donors + CSV export
![Inactive donors](02-inactive-donors.png)

### Gmail escalations
![Gmail escalations](03-gmail-escalations.png)

### RAG source attribution
![RAG sources](04-rag-sources.png)
-->

## How to capture (Windows)
- Full window: `Alt + PrtSc`, paste into Paint, save as PNG.
- Region: `Win + Shift + S` (Snip & Sketch), then save.
