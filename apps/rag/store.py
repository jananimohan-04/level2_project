"""
FAISS-backed vector store with metadata sidecar.

Vectors are L2-normalised on the way in, so an inner-product FAISS index
(`IndexFlatIP`) yields cosine similarity directly. The index and a parallel
list of document metadata are persisted to `settings.VECTORSTORE_DIR`.

If `faiss` cannot be imported for any reason, the store transparently falls
back to a NumPy brute-force search over the same vectors, so retrieval never
hard-fails on the platform.
"""
from __future__ import annotations

import json
import logging
import pickle
from pathlib import Path

import numpy as np
from django.conf import settings

logger = logging.getLogger("apps.rag")

try:
    import faiss  # type: ignore

    _HAS_FAISS = True
except Exception:  # pragma: no cover
    _HAS_FAISS = False
    logger.warning("faiss not available; using NumPy brute-force vector search.")


class VectorStore:
    def __init__(self, dim: int, name: str = "donors"):
        self.dim = dim
        self.name = name
        self.dir = Path(settings.VECTORSTORE_DIR)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._index = None
        self._vectors: np.ndarray | None = None  # fallback path
        self.metadata: list[dict] = []

    # ── paths ─────────────────────────────────────────────────────────
    @property
    def _index_path(self) -> Path:
        return self.dir / f"{self.name}.faiss"

    @property
    def _meta_path(self) -> Path:
        return self.dir / f"{self.name}.meta.pkl"

    @property
    def _vec_path(self) -> Path:
        return self.dir / f"{self.name}.vectors.npy"

    # ── build ─────────────────────────────────────────────────────────
    def build(self, vectors: list[list[float]], metadata: list[dict]) -> None:
        arr = np.asarray(vectors, dtype="float32")
        self.metadata = metadata
        if _HAS_FAISS:
            index = faiss.IndexFlatIP(self.dim)
            index.add(arr)
            self._index = index
        else:
            self._vectors = arr
        self.save()
        logger.info("Built vector index '%s' with %d documents.", self.name, len(metadata))

    def save(self) -> None:
        if _HAS_FAISS and self._index is not None:
            faiss.write_index(self._index, str(self._index_path))
        elif self._vectors is not None:
            np.save(self._vec_path, self._vectors)
        with open(self._meta_path, "wb") as fh:
            pickle.dump(self.metadata, fh)

    def load(self) -> bool:
        if not self._meta_path.exists():
            return False
        with open(self._meta_path, "rb") as fh:
            self.metadata = pickle.load(fh)
        if _HAS_FAISS and self._index_path.exists():
            self._index = faiss.read_index(str(self._index_path))
            return True
        if self._vec_path.exists():
            self._vectors = np.load(self._vec_path)
            return True
        return False

    @property
    def is_ready(self) -> bool:
        return bool(self.metadata) and (self._index is not None or self._vectors is not None)

    @property
    def size(self) -> int:
        return len(self.metadata)

    # ── search ────────────────────────────────────────────────────────
    def search(self, query_vec: list[float], k: int = 5) -> list[dict]:
        if not self.is_ready:
            return []
        q = np.asarray([query_vec], dtype="float32")
        if _HAS_FAISS and self._index is not None:
            scores, idxs = self._index.search(q, min(k, self.size))
            pairs = zip(idxs[0].tolist(), scores[0].tolist())
        else:
            sims = (self._vectors @ q[0])  # cosine since both normalised
            order = np.argsort(-sims)[:k]
            pairs = ((int(i), float(sims[i])) for i in order)

        results = []
        for idx, score in pairs:
            if idx < 0:
                continue
            item = dict(self.metadata[idx])
            item["score"] = round(float(score), 4)
            results.append(item)
        return results
