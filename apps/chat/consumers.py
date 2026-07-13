"""
WebSocket chat consumer (Django Channels).

Protocol (JSON messages):
    client -> server: {"type": "message", "text": "...", "conversation_id": <int|null>}
    server -> client: {"type": "meta",  ...structured metadata...}
                      {"type": "chunk", "delta": "..."}         (streamed repeatedly)
                      {"type": "done",  "conversation_id": <int>, "message_id": <int>}
                      {"type": "error", "detail": "..."}
                      {"type": "history", "messages": [...]}    (on connect / request)

Authentication uses the session (AuthMiddlewareStack). Unauthenticated sockets
are closed. Chat history is persisted so it survives refresh/reconnect.
"""
import json
import logging

from asgiref.sync import sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from .models import Conversation, Message
from .orchestrator import answer_stream

logger = logging.getLogger("apps.chat")

_STOP = object()  # sentinel marking generator exhaustion across the async boundary


def _next_or_stop(gen):
    """Advance a sync generator by one step, returning `_STOP` when exhausted."""
    try:
        return next(gen)
    except StopIteration:
        return _STOP


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user")
        if self.user is None or not self.user.is_authenticated:
            await self.close(code=4401)  # unauthorized
            return
        await self.accept()
        # On connect, send the most recent conversation's history for seamless
        # reconnection after a refresh.
        history = await self._recent_history()
        await self.send(json.dumps({"type": "history", **history}))

    async def disconnect(self, code):
        logger.debug("WebSocket disconnected (%s) for %s", code, getattr(self, "user", None))

    async def receive(self, text_data=None, bytes_data=None):
        try:
            payload = json.loads(text_data or "{}")
        except json.JSONDecodeError:
            await self.send(json.dumps({"type": "error", "detail": "Invalid JSON."}))
            return

        msg_type = payload.get("type", "message")
        if msg_type == "history":
            await self.send(json.dumps({"type": "history", **await self._recent_history()}))
            return
        if msg_type != "message":
            await self.send(json.dumps({"type": "error", "detail": f"Unknown type '{msg_type}'."}))
            return

        text = (payload.get("text") or "").strip()
        if not text:
            await self.send(json.dumps({"type": "error", "detail": "Empty message."}))
            return

        conversation = await self._get_or_create_conversation(payload.get("conversation_id"))
        await self._save_message(conversation, Message.Role.USER, text)

        # ── Stream the answer ─────────────────────────────────────────
        # `answer_stream` is a synchronous generator (it does ORM + LLM work).
        # We pull it ONE chunk at a time across the sync/async boundary so each
        # token is sent to the client the moment it is produced — genuine
        # real-time streaming rather than buffering the whole answer first.
        collected = {"meta": {}}

        def _on_meta(meta):
            collected["meta"] = meta

        answer_parts: list[str] = []
        try:
            gen = answer_stream(text, self.user, on_meta=_on_meta)
            get_next = sync_to_async(_next_or_stop, thread_sensitive=True)
            while True:
                chunk = await get_next(gen)
                if chunk is _STOP:
                    break
                answer_parts.append(chunk)
                await self.send(json.dumps({"type": "chunk", "delta": chunk}))
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Streaming failed")
            await self.send(json.dumps({"type": "error", "detail": str(exc)}))
            return

        if collected["meta"]:
            await self.send(json.dumps({"type": "meta", **collected["meta"]}))

        full_answer = "".join(answer_parts).strip()
        assistant_msg = await self._save_message(
            conversation, Message.Role.ASSISTANT, full_answer, metadata=collected["meta"]
        )
        await self.send(
            json.dumps(
                {
                    "type": "done",
                    "conversation_id": conversation.id,
                    "message_id": assistant_msg.id,
                }
            )
        )

    # ── helpers ───────────────────────────────────────────────────────
    @sync_to_async
    def _get_or_create_conversation(self, conversation_id):
        if conversation_id:
            conv = Conversation.objects.filter(id=conversation_id, user=self.user).first()
            if conv:
                return conv
        return Conversation.objects.create(user=self.user, title="Chat")

    @sync_to_async
    def _save_message(self, conversation, role, content, metadata=None):
        msg = Message.objects.create(
            conversation=conversation, role=role, content=content, metadata=metadata or {}
        )
        conversation.save(update_fields=["updated_at"])
        return msg

    @sync_to_async
    def _recent_history(self):
        conv = Conversation.objects.filter(user=self.user).first()
        if not conv:
            return {"conversation_id": None, "messages": []}
        messages = [
            {
                "role": m.role,
                "content": m.content,
                "metadata": m.metadata,
                "created_at": m.created_at.isoformat(),
            }
            for m in conv.messages.all()
        ]
        return {"conversation_id": conv.id, "messages": messages}
