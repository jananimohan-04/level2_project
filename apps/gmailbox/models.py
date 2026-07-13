from django.conf import settings
from django.db import models


class GoogleCredential(models.Model):
    """Stores a user's Google OAuth token so we can call the Gmail API."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="google_credential"
    )
    token = models.TextField()
    refresh_token = models.TextField(blank=True)
    token_uri = models.CharField(max_length=255)
    client_id = models.CharField(max_length=255)
    client_secret = models.CharField(max_length=255)
    scopes = models.TextField(blank=True)  # space-separated
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"GoogleCredential<{self.user}>"
