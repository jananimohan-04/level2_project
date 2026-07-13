"""
Pluggable LLM providers with streaming.

Selection is driven by settings.LLM_PROVIDER:
    mock        deterministic, context-grounded synthesiser (no deps, no keys)
    groq        Groq API (free tier, OpenAI-compatible; requires key + `openai`)
    gemini      Google Gemini API (free tier; requires key + `google-generativeai`)
    openai      OpenAI Chat Completions (requires key + `openai`)
    anthropic   Anthropic Messages API (requires key + `anthropic`)

Every provider implements `stream(system, user) -> Iterator[str]` yielding
text chunks. `generate(...)` is a convenience that joins the stream.

The mock provider is not a canned string — it reads the retrieved context and
structured data placed in the prompt and produces a coherent, source-aware
answer. This makes the RAG pipeline demonstrable end-to-end with zero keys.
"""
from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Iterator

from django.conf import settings

logger = logging.getLogger("apps.ai")


class BaseLLM:
    def stream(self, system: str, user: str) -> Iterator[str]:  # pragma: no cover
        raise NotImplementedError

    def generate(self, system: str, user: str) -> str:
        return "".join(self.stream(system, user))


class MockLLM(BaseLLM):
    """
    Grounded mock. It does not hallucinate: it summarises the SOURCES / DATA
    blocks embedded in the user prompt and answers conversationally, streaming
    word-by-word so the WebSocket streaming UX is fully exercised.
    """

    _SOURCES_RE = re.compile(r"SOURCES:\n(.*?)(?:\n\n|$)", re.DOTALL)
    _DATA_RE = re.compile(r"DATA:\n(.*?)(?:\n\nQUESTION|$)", re.DOTALL)
    _QUESTION_RE = re.compile(r"QUESTION:\s*(.*?)\s*$", re.DOTALL)

    def stream(self, system: str, user: str) -> Iterator[str]:
        answer = self._compose(user)
        for token in answer.split(" "):
            yield token + " "

    def _compose(self, user: str) -> str:
        question = self._extract(self._QUESTION_RE, user) or "your question"
        data = self._extract(self._DATA_RE, user)
        sources = self._extract(self._SOURCES_RE, user)

        lines: list[str] = []
        if data:
            # `data` is the analytics/gmail summary line + rows; surface it.
            summary_line = data.strip().splitlines()[0] if data.strip() else ""
            if summary_line:
                lines.append(summary_line)
            body_rows = [ln for ln in data.strip().splitlines()[1:] if ln.strip()]
            if body_rows:
                lines.append("")
                lines.extend(body_rows[:15])
                if len(body_rows) > 15:
                    lines.append(f"...and {len(body_rows) - 15} more.")
        elif sources:
            lines.append("Based on the retrieved records:")
            lines.append("")
            for i, chunk in enumerate(sources.strip().splitlines()[:5], 1):
                clean = chunk.strip("- ").strip()
                if clean:
                    lines.append(f"{i}. {clean}")
        else:
            lines.append(
                "I don't have matching records for that. Try asking about "
                "inactive donors, recent donations, poor feedback, or your "
                "Gmail inbox (today's emails, unread, escalations)."
            )
        return "\n".join(lines).strip()

    @staticmethod
    def _extract(pattern: re.Pattern, text: str) -> str:
        m = pattern.search(text)
        return m.group(1).strip() if m else ""


class GeminiLLM(BaseLLM):
    """
    Google Gemini via the free Generative Language API. A single API key from
    https://aistudio.google.com/app/apikey enables real, streamed AI responses
    at no cost on the free tier.

    Gemini has no dedicated "system" role, so the system prompt is prepended to
    the user turn — the standard pattern for this API.
    """

    def __init__(self):
        import google.generativeai as genai

        genai.configure(api_key=settings.GEMINI_API_KEY)
        self._model = genai.GenerativeModel(settings.GEMINI_MODEL)

    def stream(self, system: str, user: str) -> Iterator[str]:
        prompt = f"{system}\n\n{user}"
        response = self._model.generate_content(prompt, stream=True)
        for chunk in response:
            if getattr(chunk, "text", None):
                yield chunk.text


class OpenAILLM(BaseLLM):
    def __init__(self):
        from openai import OpenAI

        self._client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self._model = settings.OPENAI_MODEL

    def stream(self, system: str, user: str) -> Iterator[str]:
        stream = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta


class GroqLLM(BaseLLM):
    """
    Groq via its OpenAI-compatible API. A single free key from
    https://console.groq.com/keys enables real, streamed AI responses with a
    generous free tier. Reuses the `openai` client pointed at Groq's base URL.
    """

    def __init__(self):
        from openai import OpenAI

        self._client = OpenAI(
            api_key=settings.GROQ_API_KEY,
            base_url="https://api.groq.com/openai/v1",
        )
        self._model = settings.GROQ_MODEL

    def stream(self, system: str, user: str) -> Iterator[str]:
        stream = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta


class AnthropicLLM(BaseLLM):
    def __init__(self):
        import anthropic

        self._client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self._model = settings.ANTHROPIC_MODEL

    def stream(self, system: str, user: str) -> Iterator[str]:
        with self._client.messages.stream(
            model=self._model,
            max_tokens=1024,
            system=system,
            messages=[{"role": "user", "content": user}],
        ) as stream:
            for text in stream.text_stream:
                yield text


@lru_cache(maxsize=1)
def get_llm() -> BaseLLM:
    provider = settings.LLM_PROVIDER
    try:
        if provider == "groq" and settings.GROQ_API_KEY:
            return GroqLLM()
        if provider == "gemini" and settings.GEMINI_API_KEY:
            return GeminiLLM()
        if provider == "openai" and settings.OPENAI_API_KEY:
            return OpenAILLM()
        if provider == "anthropic" and settings.ANTHROPIC_API_KEY:
            return AnthropicLLM()
    except Exception as exc:
        logger.warning("LLM provider '%s' unavailable (%s); using mock.", provider, exc)
    if provider not in {"mock", "groq", "gemini", "openai", "anthropic"}:
        logger.warning("Unknown LLM_PROVIDER '%s'; using mock.", provider)
    return MockLLM()
