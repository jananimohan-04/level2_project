"""
Donor analytics — the business logic behind donor questions.

Every function returns a list of plain dicts (JSON-serialisable) plus, where
useful, a short human summary. The chat orchestrator maps a detected intent to
one of these functions and feeds the structured result to the LLM as context.

Key definition from the assessment:
    Inactive Donor = donated during the PREVIOUS month but has NOT donated
                     during the CURRENT month.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date

from django.db.models import Max, Q
from django.utils import timezone

from .models import Donation, Donor

POOR_FEEDBACK = ["Poor", "No Follow-up"]


@dataclass
class AnalyticsResult:
    """Uniform envelope so the orchestrator can treat every query the same."""

    title: str
    rows: list[dict] = field(default_factory=list)
    summary: str = ""

    @property
    def count(self) -> int:
        return len(self.rows)


def _first_of_month(d: date) -> date:
    return d.replace(day=1)


def _prev_month_range(today: date) -> tuple[date, date]:
    """Return (first_day, last_day) of the month before `today`."""
    first_this = _first_of_month(today)
    # last day of previous month = day before first of this month
    last_prev = first_this.fromordinal(first_this.toordinal() - 1)
    first_prev = _first_of_month(last_prev)
    return first_prev, last_prev


def _serialize(donor: Donor) -> dict:
    return {
        "uqid": donor.uqid,
        "name": donor.name,
        "email": donor.email,
        "status": donor.status,
        "feedback": donor.feedback,
        "rating": donor.rating,
        "donation_date": donor.donation_date.isoformat() if donor.donation_date else None,
        "service_date": donor.service_date.isoformat() if donor.service_date else None,
    }


# ── Individual analytics queries ──────────────────────────────────────
def inactive_donors() -> AnalyticsResult:
    """Donated last month, not this month (per the assessment definition)."""
    today = timezone.localdate()
    first_this = _first_of_month(today)
    first_prev, last_prev = _prev_month_range(today)

    donated_prev = set(
        Donation.objects.filter(
            donation_date__gte=first_prev, donation_date__lte=last_prev
        ).values_list("donor_id", flat=True)
    )
    donated_this = set(
        Donation.objects.filter(donation_date__gte=first_this).values_list(
            "donor_id", flat=True
        )
    )
    inactive_ids = donated_prev - donated_this
    donors = Donor.objects.filter(id__in=inactive_ids)
    rows = [_serialize(d) for d in donors]
    return AnalyticsResult(
        title="Inactive donors (gave last month, not this month)",
        rows=rows,
        summary=(
            f"{len(rows)} donor(s) donated in {first_prev:%B %Y} "
            f"but have not donated so far in {first_this:%B %Y}."
        ),
    )


def recent_donors(days: int = 7, limit: int = 25) -> AnalyticsResult:
    today = timezone.localdate()
    cutoff = today.fromordinal(today.toordinal() - days)
    donors = Donor.objects.filter(donation_date__gte=cutoff)[:limit]
    rows = [_serialize(d) for d in donors]
    return AnalyticsResult(
        title=f"Recent donors (last {days} days)",
        rows=rows,
        summary=f"{len(rows)} donor(s) donated since {cutoff:%Y-%m-%d}.",
    )


def todays_donations() -> AnalyticsResult:
    today = timezone.localdate()
    donor_ids = Donation.objects.filter(donation_date=today).values_list(
        "donor_id", flat=True
    )
    donors = Donor.objects.filter(id__in=set(donor_ids))
    rows = [_serialize(d) for d in donors]
    return AnalyticsResult(
        title="Today's donations",
        rows=rows,
        summary=f"{len(rows)} donation(s) recorded today ({today:%Y-%m-%d}).",
    )


def poor_feedback_donors() -> AnalyticsResult:
    donors = Donor.objects.filter(feedback__in=POOR_FEEDBACK)
    rows = [_serialize(d) for d in donors]
    return AnalyticsResult(
        title="Donors with poor feedback",
        rows=rows,
        summary=f"{len(rows)} donor(s) left poor / no-follow-up feedback.",
    )


def paid_last_month_not_this() -> AnalyticsResult:
    """Alias of the inactive-donor definition, phrased for that question."""
    result = inactive_donors()
    result.title = "Donors who paid last month but not this month"
    return result


def all_donors(limit: int | None = None) -> AnalyticsResult:
    qs = Donor.objects.all()
    if limit:
        qs = qs[:limit]
    rows = [_serialize(d) for d in qs]
    return AnalyticsResult(
        title="All donors",
        rows=rows,
        summary=f"{len(rows)} donor(s).",
    )


def status_breakdown() -> AnalyticsResult:
    active = Donor.objects.filter(status=Donor.Status.ACTIVE).count()
    inactive = Donor.objects.filter(status=Donor.Status.INACTIVE).count()
    return AnalyticsResult(
        title="Donor status breakdown",
        rows=[{"status": "Active", "count": active}, {"status": "Inactive", "count": inactive}],
        summary=f"{active} active and {inactive} inactive donors.",
    )


# ── CSV export ────────────────────────────────────────────────────────
def export_csv(rows: list[dict]) -> str:
    """Serialise donor rows to a CSV string."""
    if not rows:
        return ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()
