"""
RAG pipeline.

    index_donors()   -> embed every donor's natural-language document and build
                        the FAISS vector store.
    retrieve(query)  -> embed the query, return top-k source-aware documents.

The retrieved documents carry `source` metadata (donor UQID) so responses can
be source-attributed, satisfying the "source-aware AI responses" requirement.
"""
from __future__ import annotations

import logging

from apps.ai.embeddings import get_embedder
from apps.donors.models import Donor

from .store import VectorStore

logger = logging.getLogger("apps.rag")

_store: VectorStore | None = None


def _build_documents() -> tuple[list[str], list[dict]]:
    texts, metadata = [], []
    for donor in Donor.objects.all().iterator():
        texts.append(donor.as_document())
        metadata.append(
            {
                "source": donor.uqid,
                "name": donor.name,
                "text": donor.as_document(),
                "status": donor.status,
                "feedback": donor.feedback,
            }
        )
    return texts, metadata


def index_donors() -> int:
    """(Re)build the donor vector index. Returns number of documents indexed."""
    global _store
    embedder = get_embedder()
    texts, metadata = _build_documents()
    if not texts:
        logger.warning("No donors to index. Run `seed_donors` first.")
        return 0
    vectors = embedder.embed(texts)
    store = VectorStore(dim=embedder.dim, name="donors")
    store.build(vectors, metadata)
    _store = store
    return len(texts)


def get_store() -> VectorStore:
    """Return the loaded store, loading (or lazily building) as needed."""
    global _store
    if _store is not None and _store.is_ready:
        return _store
    embedder = get_embedder()
    store = VectorStore(dim=embedder.dim, name="donors")
    if store.load() and store.is_ready:
        _store = store
        return store
    # Not built yet — build on demand if donors exist.
    if Donor.objects.exists():
        index_donors()
        return _store  # type: ignore[return-value]
    _store = store
    return store


def retrieve(query: str, k: int = 5) -> list[dict]:
    store = get_store()
    if not store.is_ready:
        return []
    embedder = get_embedder()
    query_vec = embedder.embed([query])[0]
    return store.search(query_vec, k=k)


def format_sources(docs: list[dict]) -> str:
    """Render retrieved docs as a SOURCES block for the LLM prompt."""
    if not docs:
        return ""
    lines = []
    for d in docs:
        lines.append(f"- [{d['source']}] {d['text']} (relevance {d.get('score', 0)})")
    return "\n".join(lines)
