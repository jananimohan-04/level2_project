"""Gmail API: OAuth connect/callback/status + email query endpoints."""
import logging

from django.conf import settings
from django.shortcuts import redirect
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .service import get_service

logger = logging.getLogger("apps.gmailbox")


def _serialize_many(msgs: list[dict]) -> list[dict]:
    result = []
    for m in msgs:
        item = dict(m)
        item["date"] = m["date"].isoformat()
        result.append(item)
    return result


# ── OAuth ─────────────────────────────────────────────────────────────
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def oauth_start(request):
    if not settings.GMAIL_ENABLED:
        return Response(
            {
                "enabled": False,
                "detail": "Gmail is running in MOCK mode. Set GMAIL_ENABLED=True "
                "and Google OAuth credentials in .env to connect a real inbox.",
            }
        )
    from .oauth import authorization_url

    url, state = authorization_url()
    request.session["gmail_oauth_state"] = state
    return Response({"authorization_url": url})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def oauth_callback(request):
    from .oauth import exchange_code

    code = request.query_params.get("code")
    state = request.query_params.get("state") or request.session.get("gmail_oauth_state")
    if not code:
        return Response({"error": "Missing authorization code."}, status=400)
    try:
        exchange_code(code=code, state=state, user=request.user)
    except Exception as exc:
        logger.exception("OAuth callback failed")
        return Response({"error": str(exc)}, status=400)
    return redirect("/chat/?gmail=connected")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def gmail_status(request):
    service = get_service(request.user)
    return Response(
        {
            "enabled": settings.GMAIL_ENABLED,
            "backend": service.backend,
            "connected": service.backend == "gmail",
        }
    )


# ── Email queries ─────────────────────────────────────────────────────
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def today_emails(request):
    return Response(_serialize_many(get_service(request.user).today()))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def latest_emails(request):
    n = int(request.query_params.get("n", 3))
    return Response(_serialize_many(get_service(request.user).latest(n)))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def escalation_emails(request):
    n = int(request.query_params.get("n", 2))
    return Response(_serialize_many(get_service(request.user).escalations(n)))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def unread_emails(request):
    return Response(_serialize_many(get_service(request.user).unread()))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def search_emails(request):
    term = request.query_params.get("q", "")
    return Response(_serialize_many(get_service(request.user).search(term)))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def summarize_today(request):
    return Response(get_service(request.user).summarize_today())
