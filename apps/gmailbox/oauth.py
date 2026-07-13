"""
Google OAuth 2.0 helpers for Gmail (read-only).

Uses google-auth-oauthlib's Flow with client config sourced from environment
variables (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET), so no credentials.json
file needs to be committed. Tokens are persisted per-user in GoogleCredential.
"""
from __future__ import annotations

import logging

from django.conf import settings

logger = logging.getLogger("apps.gmailbox")

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def _client_config() -> dict:
    return {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_OAUTH_REDIRECT_URI],
        }
    }


def build_flow(state: str | None = None):
    from google_auth_oauthlib.flow import Flow

    flow = Flow.from_client_config(
        _client_config(), scopes=SCOPES, state=state
    )
    flow.redirect_uri = settings.GOOGLE_OAUTH_REDIRECT_URI
    return flow


def authorization_url() -> tuple[str, str]:
    flow = build_flow()
    url, state = flow.authorization_url(
        access_type="offline", include_granted_scopes="true", prompt="consent"
    )
    return url, state


def exchange_code(code: str, state: str, user) -> None:
    """Exchange an authorization code for tokens and persist them."""
    import os

    from .models import GoogleCredential

    # Google may return MORE scopes than we requested (e.g. it appends openid/email
    # when include_granted_scopes=true). oauthlib treats that as a "scope changed"
    # error by default; relaxing this env flag lets the token exchange succeed.
    os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

    flow = build_flow(state=state)
    flow.fetch_token(code=code)
    creds = flow.credentials
    GoogleCredential.objects.update_or_create(
        user=user,
        defaults={
            "token": creds.token,
            "refresh_token": creds.refresh_token or "",
            "token_uri": creds.token_uri,
            "client_id": creds.client_id,
            "client_secret": creds.client_secret,
            "scopes": " ".join(creds.scopes or SCOPES),
        },
    )
    logger.info("Stored Google credentials for %s", user)


def load_credentials(user):
    """Return google.oauth2.credentials.Credentials for a user, or None."""
    from google.oauth2.credentials import Credentials

    from .models import GoogleCredential

    try:
        row = GoogleCredential.objects.get(user=user)
    except GoogleCredential.DoesNotExist:
        return None

    creds = Credentials(
        token=row.token,
        refresh_token=row.refresh_token or None,
        token_uri=row.token_uri,
        client_id=row.client_id,
        client_secret=row.client_secret,
        scopes=row.scopes.split() if row.scopes else SCOPES,
    )
    # Refresh if expired and we have a refresh token.
    if creds.expired and creds.refresh_token:
        from google.auth.transport.requests import Request

        creds.refresh(Request())
        row.token = creds.token
        row.save(update_fields=["token"])
    return creds
