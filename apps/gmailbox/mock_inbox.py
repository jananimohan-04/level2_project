"""
Realistic mock inbox used when Gmail OAuth is not configured.

Dates are computed relative to "today" at call time so that "today's emails"
and "latest emails" queries always have fresh, demonstrable results. Two
messages are flagged as escalations and several are unread.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from django.utils import timezone


def _messages() -> list[dict]:
    now = timezone.now()
    today = now.replace(hour=9, minute=15, second=0, microsecond=0)

    def at(days_ago: float, hour: int, minute: int) -> datetime:
        base = now - timedelta(days=days_ago)
        return base.replace(hour=hour, minute=minute, second=0, microsecond=0)

    return [
        {
            "id": "m001",
            "sender": "Priya Devi <priya.devi@example.org>",
            "subject": "URGENT: Donation receipt not received",
            "snippet": "I donated last week but haven't received my 80G receipt. "
            "Please escalate this immediately.",
            "body": "Hello team, I donated INR 5000 last week but haven't received "
            "my 80G tax receipt yet. This is urgent as I need it for filing. "
            "Please escalate.",
            "date": today.replace(hour=8, minute=5),
            "unread": True,
            "escalation": True,
            "labels": ["INBOX", "IMPORTANT"],
        },
        {
            "id": "m002",
            "sender": "Volunteer Desk <volunteer@m7corp.example>",
            "subject": "Today's field service schedule",
            "snippet": "The service team will visit 4 locations today. Reply to confirm.",
            "body": "Today's schedule: 10am East ward, 12pm clinic, 3pm school drive, "
            "5pm wrap-up. Please confirm attendance.",
            "date": today.replace(hour=7, minute=40),
            "unread": True,
            "escalation": False,
            "labels": ["INBOX"],
        },
        {
            "id": "m003",
            "sender": "Arun Kumar <arun.kumar@example.com>",
            "subject": "Thank you for the wonderful service",
            "snippet": "Just wanted to say the field team was excellent yesterday.",
            "body": "The field team was excellent yesterday. Rating 5/5. Keep it up!",
            "date": today.replace(hour=9, minute=2),
            "unread": False,
            "escalation": False,
            "labels": ["INBOX"],
        },
        {
            "id": "m004",
            "sender": "Compliance <compliance@m7corp.example>",
            "subject": "ESCALATION: Complaint from donor DNR1002",
            "snippet": "A formal complaint was logged. Needs response within 24h.",
            "body": "Donor DNR1002 has logged a formal complaint about follow-up. "
            "This is an escalation requiring a response within 24 hours.",
            "date": at(1, 16, 30),
            "unread": True,
            "escalation": True,
            "labels": ["INBOX", "IMPORTANT"],
        },
        {
            "id": "m005",
            "sender": "John Peter <john.peter@example.com>",
            "subject": "Monthly newsletter feedback",
            "snippet": "Loved the July newsletter. A few suggestions inside.",
            "body": "Loved the July newsletter. Suggestion: add impact metrics.",
            "date": at(2, 11, 10),
            "unread": False,
            "escalation": False,
            "labels": ["INBOX"],
        },
        {
            "id": "m006",
            "sender": "Finance Team <finance@m7corp.example>",
            "subject": "Q2 donation summary attached",
            "snippet": "Please find the Q2 donation reconciliation attached.",
            "body": "Attached is the Q2 donation reconciliation. Total INR 12.4L.",
            "date": at(3, 14, 0),
            "unread": True,
            "escalation": False,
            "labels": ["INBOX"],
        },
        {
            "id": "m007",
            "sender": "Priya Devi <priya.devi@example.org>",
            "subject": "Re: Donation receipt not received",
            "snippet": "Following up on my earlier email. Still no receipt.",
            "body": "Following up again — still no receipt. Please prioritise.",
            "date": at(4, 10, 45),
            "unread": False,
            "escalation": False,
            "labels": ["INBOX"],
        },
    ]


def get_mock_messages() -> list[dict]:
    msgs = _messages()
    msgs.sort(key=lambda m: m["date"], reverse=True)
    return msgs
