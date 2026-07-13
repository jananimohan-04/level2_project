"""
Email service — unifies the real Gmail API and the mock inbox behind one
interface, then implements the queries required by the assessment:

    today's emails, latest three, escalations, unread, summarise today,
    search by sender or subject.

`GmailService.for_user(user)` returns a live Gmail-backed service when the user
has connected their Google account (stored credentials) AND GMAIL_ENABLED is
true; otherwise it returns a MockEmailService so the chatbot always works.
"""
from __future__ import annotations

import base64
import logging
from datetime import datetime

from django.conf import settings
from django.utils import timezone

from .mock_inbox import get_mock_messages

logger = logging.getLogger("apps.gmailbox")

ESCALATION_KEYWORDS = ("urgent", "escalation", "escalate", "complaint", "asap", "immediately")


class BaseEmailService:
    backend = "base"

    def list_messages(self) -> list[dict]:  # pragma: no cover
        raise NotImplementedError

    # ── Required queries (shared logic over normalised messages) ──────
    def today(self) -> list[dict]:
        today = timezone.localdate()
        return [m for m in self.list_messages() if m["date"].date() == today]

    def latest(self, n: int = 3) -> list[dict]:
        return self.list_messages()[:n]

    def escalations(self, n: int = 2) -> list[dict]:
        flagged = [m for m in self.list_messages() if self._is_escalation(m)]
        return flagged[:n] if n else flagged

    def unread(self) -> list[dict]:
        return [m for m in self.list_messages() if m.get("unread")]

    def search(self, term: str) -> list[dict]:
        term = (term or "").lower().strip()
        if not term:
            return []
        return [
            m
            for m in self.list_messages()
            if term in m["sender"].lower() or term in m["subject"].lower()
        ]

    def summarize_today(self) -> dict:
        msgs = self.today()
        senders = sorted({m["sender"].split("<")[0].strip() for m in msgs})
        escalations = [m for m in msgs if self._is_escalation(m)]
        return {
            "count": len(msgs),
            "unread": sum(1 for m in msgs if m.get("unread")),
            "escalations": len(escalations),
            "senders": senders,
            "subjects": [m["subject"] for m in msgs],
        }

    @staticmethod
    def _is_escalation(m: dict) -> bool:
        if m.get("escalation"):
            return True
        text = f"{m['subject']} {m.get('snippet', '')}".lower()
        return any(k in text for k in ESCALATION_KEYWORDS)


class MockEmailService(BaseEmailService):
    backend = "mock"

    def list_messages(self) -> list[dict]:
        return get_mock_messages()


class GmailService(BaseEmailService):
    backend = "gmail"

    def __init__(self, credentials):
        from googleapiclient.discovery import build

        self._service = build("gmail", "v1", credentials=credentials, cache_discovery=False)

    def list_messages(self, max_results: int = 25) -> list[dict]:
        resp = (
            self._service.users()
            .messages()
            .list(userId="me", maxResults=max_results, labelIds=["INBOX"])
            .execute()
        )
        out = []
        for meta in resp.get("messages", []):
            full = (
                self._service.users()
                .messages()
                .get(userId="me", id=meta["id"], format="full")
                .execute()
            )
            out.append(self._normalise(full))
        out.sort(key=lambda m: m["date"], reverse=True)
        return out

    def _normalise(self, msg: dict) -> dict:
        headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
        ts = int(msg.get("internalDate", "0")) / 1000
        date = datetime.fromtimestamp(ts, tz=timezone.get_current_timezone())
        label_ids = msg.get("labelIds", [])
        return {
            "id": msg["id"],
            "sender": headers.get("from", "unknown"),
            "subject": headers.get("subject", "(no subject)"),
            "snippet": msg.get("snippet", ""),
            "body": self._extract_body(msg["payload"]),
            "date": date,
            "unread": "UNREAD" in label_ids,
            "escalation": False,  # derived by keyword logic in base class
            "labels": label_ids,
        }

    @staticmethod
    def _extract_body(payload: dict) -> str:
        def decode(data: str) -> str:
            return base64.urlsafe_b64decode(data.encode()).decode("utf-8", "ignore")

        if payload.get("body", {}).get("data"):
            return decode(payload["body"]["data"])
        for part in payload.get("parts", []):
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                return decode(part["body"]["data"])
        return ""

    # ── Factory ───────────────────────────────────────────────────────
    @staticmethod
    def for_user(user) -> BaseEmailService:
        """Return a live Gmail service if connected, else the mock service."""
        if not settings.GMAIL_ENABLED:
            return MockEmailService()
        try:
            from .oauth import load_credentials

            creds = load_credentials(user)
            if creds is None:
                return MockEmailService()
            return GmailService(creds)
        except Exception as exc:
            logger.warning("Falling back to mock inbox (%s).", exc)
            return MockEmailService()


def get_service(user) -> BaseEmailService:
    return GmailService.for_user(user)
