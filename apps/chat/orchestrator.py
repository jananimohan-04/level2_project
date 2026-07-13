"""
Chat orchestration — turns a natural-language question into a grounded,
source-aware answer.

Flow:
    1. Detect intent (donor analytics / gmail / general RAG).
    2. Fetch structured data (analytics query, gmail query) and/or retrieve
       RAG documents.
    3. Build a prompt containing DATA + SOURCES blocks.
    4. Stream the LLM's answer (the mock LLM grounds itself on those blocks).

`answer_stream()` is a generator of text chunks so the consumer can stream over
the WebSocket. It also returns structured metadata (rows, sources, intent) via
the final `on_meta` callback for the UI to render tables and citations.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Callable, Iterator

from apps.ai.llm import get_llm
from apps.donors import analytics
from apps.gmailbox.service import get_service
from apps.rag import pipeline as rag

logger = logging.getLogger("apps.chat")

SYSTEM_PROMPT = (
    "You are M7 Assistant, an AI for a donor-management team. Answer clearly and "
    "concisely using ONLY the DATA and SOURCES provided. Cite donor UQIDs or email "
    "senders when relevant. If nothing relevant is provided, say so honestly.\n"
    "The FIRST line of the DATA block is an authoritative summary that already "
    "answers the question (e.g. how many donors qualified and why) — lead your "
    "answer with it and treat it as the ground truth. The per-row `status=` field "
    "is a separate account-level flag and does NOT override that summary; never "
    "contradict the summary's count based on individual row statuses."
)


@dataclass
class Intent:
    kind: str  # "donor" | "gmail" | "rag"
    action: str  # specific handler name
    params: dict = field(default_factory=dict)


# ── Intent detection (rule-based; robust and explainable) ─────────────
DONOR_RULES = [
    (r"\binactive\b", "inactive"),
    (r"paid last month.*not this|last month but not this", "paid_last_month_not_this"),
    (r"\brecent\b|last (\d+ )?days|this week", "recent"),
    (r"today'?s? donation|donations today", "today"),
    (r"poor feedback|bad feedback|unhappy|negative feedback", "poor_feedback"),
    (r"\bexport\b.*csv|csv.*donor|download donor", "export"),
    (r"\bactive\b|status breakdown|how many donors|all donors|list donors", "all"),
]

# Order matters: most specific patterns first (e.g. "summarize" before "today").
GMAIL_RULES = [
    (r"summari[sz]e", "summary_today"),
    (r"escalation|urgent email|complaint email", "escalations"),
    (r"unread", "unread"),
    (r"search email|email from|email about|emails from|emails about|find email", "search"),
    (r"today'?s? email|emails today", "today"),
    (r"latest (\d+ )?email|recent email|last (\d+ )?email|latest \w+ email", "latest"),
]


def detect_intent(text: str) -> Intent:
    t = text.lower()
    is_email = "email" in t or "inbox" in t or "gmail" in t or "escalation" in t
    if is_email:
        for pattern, action in GMAIL_RULES:
            if re.search(pattern, t):
                params = {}
                if action == "search":
                    params["term"] = _extract_search_term(text)
                return Intent(kind="gmail", action=action, params=params)
        return Intent(kind="gmail", action="latest")

    for pattern, action in DONOR_RULES:
        if re.search(pattern, t):
            return Intent(kind="donor", action=action)

    # Anything else -> RAG semantic retrieval over donor documents.
    return Intent(kind="rag", action="retrieve")


def _extract_search_term(text: str) -> str:
    # Prefer the phrase after "from/about/for/containing" (the actual query),
    # ignoring the connective and any preceding "email(s)" noun.
    m = re.search(r"(?:from|about|for|containing)\s+([\w@.\-']+(?:\s+[\w@.\-']+)*)", text, re.IGNORECASE)
    if m:
        return m.group(1).strip().rstrip("?.").strip()
    # Fallback: strip common lead-in words.
    cleaned = re.sub(r"^(search|find|show( me)?)\s+(emails?|inbox)?\s*", "", text, flags=re.IGNORECASE)
    return cleaned.strip().rstrip("?.")


# ── Data fetching ─────────────────────────────────────────────────────
DONOR_ACTIONS = {
    "inactive": analytics.inactive_donors,
    "recent": analytics.recent_donors,
    "today": analytics.todays_donations,
    "poor_feedback": analytics.poor_feedback_donors,
    "paid_last_month_not_this": analytics.paid_last_month_not_this,
    "all": analytics.all_donors,
    "export": analytics.all_donors,  # rows returned; UI offers CSV via /export
}


def _run_donor(intent: Intent) -> tuple[str, list[dict], dict]:
    func = DONOR_ACTIONS.get(intent.action, analytics.all_donors)
    result = func()
    data_lines = [result.summary]
    for row in result.rows[:25]:
        # Note: the per-row `status` account-flag is intentionally omitted from the
        # LLM context — it uses a different (30-day) rule than the analytics query
        # and would otherwise make the model contradict the authoritative summary.
        # It is still returned in `rows` below for the UI table.
        data_lines.append(
            f"- {row.get('uqid')} {row.get('name')} "
            f"| feedback={row.get('feedback')} | last donation={row.get('donation_date')}"
        )
    meta = {
        "intent": "donor",
        "action": intent.action,
        "title": result.title,
        "count": result.count,
        "rows": result.rows,
        "csv_available": True,
        "csv_query": {
            "inactive": "inactive",
            "recent": "recent",
            "today": "today",
            "poor_feedback": "poor_feedback",
            "paid_last_month_not_this": "paid_last_month_not_this",
            "all": "all",
            "export": "all",
        }.get(intent.action, "all"),
    }
    return "\n".join(data_lines), [], meta


def _run_gmail(intent: Intent, user) -> tuple[str, list[dict], dict]:
    service = get_service(user)
    action = intent.action
    if action == "today":
        msgs, title = service.today(), "Today's emails"
    elif action == "escalations":
        msgs, title = service.escalations(2), "Escalation emails"
    elif action == "unread":
        msgs, title = service.unread(), "Unread emails"
    elif action == "search":
        term = intent.params.get("term", "")
        msgs, title = service.search(term), f"Emails matching '{term}'"
    elif action == "summary_today":
        summary = service.summarize_today()
        data = (
            f"Today you have {summary['count']} email(s), "
            f"{summary['unread']} unread, {summary['escalations']} escalation(s). "
            f"Senders: {', '.join(summary['senders']) or 'none'}."
        )
        meta = {"intent": "gmail", "action": action, "title": "Today's inbox summary", "summary": summary}
        return data, [], meta
    else:  # latest
        msgs, title = service.latest(3), "Latest emails"

    data_lines = [f"{title}: {len(msgs)} message(s)."]
    rows = []
    for m in msgs:
        flag = " [ESCALATION]" if service._is_escalation(m) else ""
        unread = " (unread)" if m.get("unread") else ""
        data_lines.append(f"- From {m['sender']} — “{m['subject']}”{flag}{unread}: {m['snippet']}")
        rows.append(
            {
                "sender": m["sender"],
                "subject": m["subject"],
                "snippet": m["snippet"],
                "date": m["date"].isoformat(),
                "unread": m.get("unread", False),
                "escalation": service._is_escalation(m),
            }
        )
    meta = {"intent": "gmail", "action": action, "title": title, "backend": service.backend, "rows": rows}
    return "\n".join(data_lines), [], meta


def _run_rag(text: str) -> tuple[str, list[dict], dict]:
    docs = rag.retrieve(text, k=5)
    sources_block = rag.format_sources(docs)
    meta = {
        "intent": "rag",
        "action": "retrieve",
        "sources": [{"source": d["source"], "score": d.get("score")} for d in docs],
    }
    return "", docs, meta


# ── Prompt assembly + streaming ───────────────────────────────────────
def build_prompt(question: str, data_block: str, docs: list[dict]) -> str:
    sources_block = rag.format_sources(docs)
    sections = []
    if data_block:
        sections.append(f"DATA:\n{data_block}")
    if sources_block:
        sections.append(f"SOURCES:\n{sources_block}")
    sections.append(f"QUESTION: {question}")
    return "\n\n".join(sections)


def answer_stream(
    question: str, user, on_meta: Callable[[dict], None] | None = None
) -> Iterator[str]:
    """Yield answer text chunks; invoke `on_meta` once with structured metadata."""
    intent = detect_intent(question)
    logger.debug("Intent: %s/%s", intent.kind, intent.action)

    if intent.kind == "donor":
        data_block, docs, meta = _run_donor(intent)
    elif intent.kind == "gmail":
        data_block, docs, meta = _run_gmail(intent, user)
    else:
        data_block, docs, meta = _run_rag(question)

    if on_meta:
        on_meta(meta)

    prompt = build_prompt(question, data_block, docs)
    llm = get_llm()
    yield from llm.stream(SYSTEM_PROMPT, prompt)
