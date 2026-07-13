"""Chat REST API (conversation history) + server-rendered page shells."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import Conversation
from .serializers import ConversationListSerializer, ConversationSerializer


class ConversationViewSet(viewsets.ReadOnlyModelViewSet):
    """List a user's conversations and retrieve full message history."""

    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Conversation.objects.filter(user=self.request.user)

    def get_serializer_class(self):
        if self.action == "list":
            return ConversationListSerializer
        return ConversationSerializer


# ── Page shells ───────────────────────────────────────────────────────
def login_page(request):
    return render(request, "login.html")


def chat_page(request):
    # The template itself handles the "not logged in -> show login" redirect
    # client-side using the stored token, so we don't force a server redirect.
    return render(request, "chat.html")
