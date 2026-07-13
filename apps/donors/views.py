"""Donor REST API: list/retrieve donors, run analytics, export CSV."""
import logging

from django.http import HttpResponse
from rest_framework import viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import analytics
from .models import Donor
from .serializers import DonorSerializer

logger = logging.getLogger("apps.donors")

# Maps a query name -> analytics function, reused by both the API and chat.
ANALYTICS_QUERIES = {
    "inactive": analytics.inactive_donors,
    "recent": analytics.recent_donors,
    "today": analytics.todays_donations,
    "poor_feedback": analytics.poor_feedback_donors,
    "paid_last_month_not_this": analytics.paid_last_month_not_this,
    "all": analytics.all_donors,
    "status_breakdown": analytics.status_breakdown,
}


class DonorViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Donor.objects.all()
    serializer_class = DonorSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=["get"])
    def analytics(self, request):
        """`/api/donors/analytics/?q=inactive` — run a named analytics query."""
        name = request.query_params.get("q", "all")
        func = ANALYTICS_QUERIES.get(name)
        if not func:
            return Response(
                {"error": f"Unknown query '{name}'.", "available": list(ANALYTICS_QUERIES)},
                status=400,
            )
        try:
            result = func()
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Analytics query '%s' failed", name)
            return Response({"error": str(exc)}, status=500)
        return Response(
            {
                "query": name,
                "title": result.title,
                "summary": result.summary,
                "count": result.count,
                "rows": result.rows,
            }
        )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def export_csv(request):
    """`/api/donors/export/?q=inactive` — download analytics result as CSV."""
    name = request.query_params.get("q", "all")
    func = ANALYTICS_QUERIES.get(name, analytics.all_donors)
    result = func()
    csv_data = analytics.export_csv(result.rows)
    response = HttpResponse(csv_data, content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="donors_{name}.csv"'
    return response
