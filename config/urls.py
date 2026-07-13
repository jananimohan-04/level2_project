"""Root URL configuration."""
from django.contrib import admin
from django.urls import include, path

from apps.chat import views as chat_views

urlpatterns = [
    path("admin/", admin.site.urls),
    # ── API ───────────────────────────────────────────────────────────
    path("api/auth/", include("apps.accounts.urls")),
    path("api/donors/", include("apps.donors.urls")),
    path("api/gmail/", include("apps.gmailbox.urls")),
    path("api/chat/", include("apps.chat.urls")),
    # ── Frontend (server-rendered shells) ─────────────────────────────
    path("", chat_views.chat_page, name="home"),
    path("login/", chat_views.login_page, name="login"),
    path("chat/", chat_views.chat_page, name="chat"),
]
