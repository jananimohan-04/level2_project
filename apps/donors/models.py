"""
Donor relational model.

Mirrors the assessment table:
    UQID | Donor Name | Donation Date | Service Date | Status | Feedback | Rating

A `Donation` child table records each individual donation so that the
"paid last month but not this month" analytics can be computed accurately,
while the `Donor` row keeps a denormalised view of the latest donation for
fast listing and RAG document generation.
"""
from django.db import models
from django.utils import timezone


class Donor(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "Active", "Active"
        INACTIVE = "Inactive", "Inactive"

    class Feedback(models.TextChoices):
        EXCELLENT = "Excellent", "Excellent"
        GOOD = "Good", "Good"
        AVERAGE = "Average", "Average"
        POOR = "Poor", "Poor"
        NO_FOLLOWUP = "No Follow-up", "No Follow-up"

    uqid = models.CharField(max_length=20, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)

    # Denormalised "latest donation" snapshot (kept in sync by the loader).
    donation_date = models.DateField(null=True, blank=True)
    service_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.ACTIVE
    )
    feedback = models.CharField(
        max_length=20, choices=Feedback.choices, default=Feedback.GOOD
    )
    rating = models.PositiveSmallIntegerField(default=3)  # 1..5

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-donation_date", "uqid"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["donation_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.uqid} — {self.name}"

    def as_document(self) -> str:
        """A natural-language rendering used as a RAG source document."""
        parts = [
            f"Donor {self.uqid} ({self.name}).",
            f"Status: {self.status}.",
        ]
        if self.donation_date:
            parts.append(f"Last donation date: {self.donation_date:%Y-%m-%d}.")
        if self.service_date:
            parts.append(f"Service date: {self.service_date:%Y-%m-%d}.")
        parts.append(f"Feedback: {self.feedback}. Rating: {self.rating}/5.")
        if self.email:
            parts.append(f"Contact email: {self.email}.")
        return " ".join(parts)


class Donation(models.Model):
    """An individual donation event, enabling month-over-month analytics."""

    donor = models.ForeignKey(
        Donor, on_delete=models.CASCADE, related_name="donations"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    donation_date = models.DateField(db_index=True)
    service_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-donation_date"]

    def __str__(self) -> str:
        return f"{self.donor.uqid} · {self.donation_date} · {self.amount}"
