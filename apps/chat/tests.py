"""Tests for chat intent detection and RAG/orchestration wiring."""
from django.test import TestCase

from .orchestrator import _extract_search_term, detect_intent


class IntentDetectionTests(TestCase):
    CASES = {
        "Show me inactive donors": ("donor", "inactive"),
        "Show donors who paid last month but not this month": ("donor", "paid_last_month_not_this"),
        "Show recent donors": ("donor", "recent"),
        "Show today's donations": ("donor", "today"),
        "Show donors who gave poor feedback": ("donor", "poor_feedback"),
        "Export donor data as CSV": ("donor", "export"),
        "Show today's emails": ("gmail", "today"),
        "Show the latest three emails": ("gmail", "latest"),
        "Show two escalation emails": ("gmail", "escalations"),
        "Show unread emails": ("gmail", "unread"),
        "Summarize today's emails": ("gmail", "summary_today"),
        "Search emails from Priya": ("gmail", "search"),
        "Which donor gave the best feedback?": ("rag", "retrieve"),
    }

    def test_all_intents(self):
        for text, (kind, action) in self.CASES.items():
            intent = detect_intent(text)
            self.assertEqual((intent.kind, intent.action), (kind, action), msg=text)

    def test_search_term_extraction(self):
        self.assertEqual(_extract_search_term("Search emails from Priya"), "Priya")
        self.assertEqual(_extract_search_term("emails about receipt"), "receipt")
