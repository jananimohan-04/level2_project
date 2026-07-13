"""
Fake donor data generator.

Creates >= 500 donors covering the previous three months, with individual
`Donation` events so month-over-month analytics (e.g. "inactive donors")
produce meaningful results. Deterministic via --seed for reproducible demos.

Usage:
    python manage.py seed_donors                # 500 donors
    python manage.py seed_donors --count 750
    python manage.py seed_donors --flush        # wipe existing first
"""
import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone
from faker import Faker

from apps.donors.models import Donation, Donor

FEEDBACK_WEIGHTS = [
    (Donor.Feedback.EXCELLENT, 30),
    (Donor.Feedback.GOOD, 35),
    (Donor.Feedback.AVERAGE, 20),
    (Donor.Feedback.POOR, 10),
    (Donor.Feedback.NO_FOLLOWUP, 5),
]


class Command(BaseCommand):
    help = "Generate fake donor records spanning the previous three months."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=500)
        parser.add_argument("--seed", type=int, default=42)
        parser.add_argument("--flush", action="store_true", help="Delete existing donors first.")

    def handle(self, *args, **opts):
        count = opts["count"]
        random.seed(opts["seed"])
        fake = Faker()
        Faker.seed(opts["seed"])

        if opts["flush"]:
            deleted = Donor.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"Flushed existing data: {deleted}"))

        today = timezone.localdate()
        window_start = today - timedelta(days=90)  # previous ~3 months

        feedback_pool = [f for f, w in FEEDBACK_WEIGHTS for _ in range(w)]

        donors, donations = [], []
        # UQID continues from any existing max to stay unique across re-runs.
        existing = Donor.objects.count()
        start_index = 1001 + existing

        for i in range(count):
            uqid = f"DNR{start_index + i}"
            name = fake.name()

            # Each donor makes 1–4 donations somewhere in the 90-day window.
            n_events = random.randint(1, 4)
            event_dates = sorted(
                window_start + timedelta(days=random.randint(0, 89))
                for _ in range(n_events)
            )
            latest = event_dates[-1]
            feedback = random.choice(feedback_pool)
            # Rating correlates loosely with feedback.
            rating = {
                Donor.Feedback.EXCELLENT: 5,
                Donor.Feedback.GOOD: 4,
                Donor.Feedback.AVERAGE: 3,
                Donor.Feedback.POOR: 2,
                Donor.Feedback.NO_FOLLOWUP: 1,
            }[feedback]

            # A donor is "Active" if their latest donation is within 30 days.
            status = (
                Donor.Status.ACTIVE
                if (today - latest).days <= 30
                else Donor.Status.INACTIVE
            )

            donor = Donor(
                uqid=uqid,
                name=name,
                email=fake.email(),
                phone=fake.msisdn()[:12],
                donation_date=latest,
                service_date=latest + timedelta(days=random.randint(1, 3)),
                status=status,
                feedback=feedback,
                rating=rating,
            )
            donors.append((donor, event_dates))

        # Bulk create donors, then their donations.
        Donor.objects.bulk_create([d for d, _ in donors], batch_size=200)
        # Re-fetch to get PKs mapped by uqid.
        by_uqid = {d.uqid: d for d in Donor.objects.filter(
            uqid__in=[d.uqid for d, _ in donors]
        )}
        for donor, event_dates in donors:
            saved = by_uqid[donor.uqid]
            for ed in event_dates:
                donations.append(
                    Donation(
                        donor=saved,
                        amount=random.choice([250, 500, 1000, 1500, 2500, 5000]),
                        donation_date=ed,
                        service_date=ed + timedelta(days=random.randint(1, 3)),
                    )
                )
        Donation.objects.bulk_create(donations, batch_size=500)

        # Guarantee a few "today's donations" exist for the demo.
        self._ensure_today_donations(min_today=3)

        total = Donor.objects.count()
        inactive = Donor.objects.filter(status=Donor.Status.INACTIVE).count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {count} donors ({total} total, {inactive} inactive, "
                f"{len(donations)} donation events)."
            )
        )

    def _ensure_today_donations(self, min_today: int) -> None:
        today = timezone.localdate()
        existing_today = Donation.objects.filter(donation_date=today).count()
        if existing_today >= min_today:
            return
        picks = Donor.objects.order_by("?")[: (min_today - existing_today)]
        for donor in picks:
            Donation.objects.create(
                donor=donor,
                amount=random.choice([500, 1000, 2000]),
                donation_date=today,
                service_date=today,
            )
            donor.donation_date = today
            donor.service_date = today
            donor.status = Donor.Status.ACTIVE
            donor.save(update_fields=["donation_date", "service_date", "status"])
