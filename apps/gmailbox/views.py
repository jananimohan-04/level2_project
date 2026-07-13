"""Gmail API: OAuth connect/callback/status + email query endpoints."""
import logging

from django.conf import settings
from django.shortcuts import redirect
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.authentication import SessionAuthentication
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
@authentication_classes([SessionAuthentication])
@permission_classes([])  # auth handled manually below — this is a browser redirect
def oauth_callback(request):
    """
    Google redirects the *browser* here after consent, so we authenticate via the
    Django session cookie (not a DRF token). If the session was lost, send the user
    back to log in and preserve the callback URL so they land back here.
    """
    from .oauth import exchange_code

    # This is a top-level browser navigation from Google, not an API call.
    # Authenticate off the session; if absent, bounce to login rather than 401.
    if not request.user or not request.user.is_authenticated:
        logger.warning("OAuth callback hit without an authenticated session.")
        return redirect(f"{settings.LOGIN_URL}?next=/chat/")

    code = request.query_params.get("code")
    state = request.query_params.get("state") or request.session.get("gmail_oauth_state")
    if not code:
        return redirect("/chat/?gmail=error")
    try:
        exchange_code(code=code, state=state, user=request.user)
    except Exception as exc:
        logger.exception("OAuth callback failed")
        return redirect("/chat/?gmail=error")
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
