from django.urls import path

from . import views

urlpatterns = [
    # OAuth
    path("oauth/start/", views.oauth_start, name="gmail-oauth-start"),
    path("oauth/callback/", views.oauth_callback, name="gmail-oauth-callback"),
    path("status/", views.gmail_status, name="gmail-status"),
    # Queries
    path("today/", views.today_emails, name="gmail-today"),
    path("latest/", views.latest_emails, name="gmail-latest"),
    path("escalations/", views.escalation_emails, name="gmail-escalations"),
    path("unread/", views.unread_emails, name="gmail-unread"),
    path("search/", views.search_emails, name="gmail-search"),
    path("summary/today/", views.summarize_today, name="gmail-summary-today"),
]
