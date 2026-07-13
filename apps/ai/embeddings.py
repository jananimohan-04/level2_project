"""
Pluggable embedding providers.

Selection is driven by settings.EMBEDDING_PROVIDER:
    mock                    deterministic hashed embeddings (no deps, no keys)
    sentence-transformers   local model (requires `sentence-transformers`)
    openai                  OpenAI embeddings API (requires key + `openai`)

All providers expose `.dim` and `.embed(list[str]) -> list[list[float]]`.
The mock provider is intentionally deterministic so the FAISS index and any
cached vectors stay reproducible across runs and tests.
"""
from __future__ import annotations

import hashlib
import logging
import math
import re
from functools import lru_cache

from django.conf import settings

logger = logging.getLogger("apps.ai")

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class BaseEmbedder:
    dim: int = 256

    def embed(self, texts: list[str]) -> list[list[float]]:  # pragma: no cover
        raise NotImplementedError


class MockEmbedder(BaseEmbedder):
    """
    Deterministic hashing-trick embeddings.

    Each token is hashed into a fixed-size vector; token counts accumulate and
    the vector is L2-normalised. This yields genuine cosine similarity between
    texts that share vocabulary — good enough for a demonstrable RAG retrieval
    without any model download or API key.
    """

    dim = 256

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in _TOKEN_RE.findall(text.lower()):
            h = int(hashlib.md5(token.encode()).hexdigest(), 16)
            idx = h % self.dim
            sign = 1.0 if (h >> 8) % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]


class SentenceTransformerEmbedder(BaseEmbedder):
    def __init__(self):
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(settings.EMBEDDING_MODEL)
        self.dim = self._model.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return [v.tolist() for v in vectors]


class OpenAIEmbedder(BaseEmbedder):
    dim = 1536

    def __init__(self):
        from openai import OpenAI

        self._client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self._model = "text-embedding-3-small"

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self._client.embeddings.create(model=self._model, input=texts)
        return [item.embedding for item in resp.data]


@lru_cache(maxsize=1)
def get_embedder() -> BaseEmbedder:
    provider = settings.EMBEDDING_PROVIDER
    try:
        if provider == "sentence-transformers":
            return SentenceTransformerEmbedder()
        if provider == "openai" and settings.OPENAI_API_KEY:
            return OpenAIEmbedder()
    except Exception as exc:  # graceful fallback keeps the app runnable
        logger.warning("Embedding provider '%s' unavailable (%s); using mock.", provider, exc)
    if provider not in {"mock", "sentence-transformers", "openai"}:
        logger.warning("Unknown EMBEDDING_PROVIDER '%s'; using mock.", provider)
    return MockEmbedder()
