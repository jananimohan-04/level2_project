"""Tests for donor analytics — the core business rules."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from .analytics import (
    export_csv,
    inactive_donors,
    poor_feedback_donors,
    todays_donations,
)
from .models import Donation, Donor


class AnalyticsTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        first_this = self.today.replace(day=1)
        last_prev = first_this - timedelta(days=1)

        # Donor A: donated last month only -> INACTIVE by definition.
        self.a = Donor.objects.create(uqid="DNR1", name="A", donation_date=last_prev)
        Donation.objects.create(donor=self.a, donation_date=last_prev, amount=100)

        # Donor B: donated last month AND this month -> NOT inactive.
        self.b = Donor.objects.create(uqid="DNR2", name="B", donation_date=self.today)
        Donation.objects.create(donor=self.b, donation_date=last_prev, amount=100)
        Donation.objects.create(donor=self.b, donation_date=self.today, amount=100)

        # Donor C: donated only this month -> NOT inactive.
        self.c = Donor.objects.create(uqid="DNR3", name="C", donation_date=self.today)
        Donation.objects.create(donor=self.c, donation_date=self.today, amount=100)

        # Donor D: poor feedback.
        self.d = Donor.objects.create(
            uqid="DNR4", name="D", feedback=Donor.Feedback.POOR, donation_date=self.today
        )
        Donation.objects.create(donor=self.d, donation_date=self.today, amount=100)

    def test_inactive_definition(self):
        result = inactive_donors()
        ids = {r["uqid"] for r in result.rows}
        self.assertIn("DNR1", ids)          # last month, not this month
        self.assertNotIn("DNR2", ids)       # donated both months
        self.assertNotIn("DNR3", ids)       # only this month

    def test_todays_donations(self):
        result = todays_donations()
        ids = {r["uqid"] for r in result.rows}
        self.assertEqual(ids, {"DNR2", "DNR3", "DNR4"})

    def test_poor_feedback(self):
        result = poor_feedback_donors()
        self.assertEqual({r["uqid"] for r in result.rows}, {"DNR4"})

    def test_csv_export(self):
        csv_str = export_csv(inactive_donors().rows)
        self.assertIn("uqid,name,email", csv_str.splitlines()[0])
        self.assertIn("DNR1", csv_str)


class DonorModelTests(TestCase):
    def test_as_document(self):
        d = Donor.objects.create(uqid="DNR9", name="Zoe", donation_date=timezone.localdate())
        doc = d.as_document()
        self.assertIn("DNR9", doc)
        self.assertIn("Zoe", doc)
