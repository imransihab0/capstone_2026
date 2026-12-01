"""ChromaDB knowledge-base store over the official agronomy corpus.

The corpus is the project's ground truth: BARC's Fertilizer Recommendation
Guide, BRRI's rice guide, the SRDI Soil Fertility Atlas, DAE agromet advisories,
BBS statistics and the DAM division-wise market price reports. Chunks are
embedded locally by Chroma's bundled sentence-transformer, so retrieval needs no
API key and costs nothing per query — which matters for a project that must
survive a rural connection and a student budget.

Retrieval returns the source document name with every chunk. That is not a
nicety: invariant #3 requires each agronomic claim to be traceable to the
publication it came from, and the agent is instructed to cite exactly these
names.
"""

from __future__ import annotations

from typing import Any

from ..config import CHROMA_DIR

COLLECTION_NAME = "agrisense_kb"

_client = None
_collection = None


def get_collection(create: bool = False):
    """The persistent Chroma collection, opened on first use."""
    global _client, _collection
    if _client is None:
        import chromadb

        _client = chromadb.PersistentClient(path=CHROMA_DIR)
    if _collection is None:
        _collection = _client.get_or_create_collection(
            COLLECTION_NAME,
            # Cosine space, not Chroma's default squared-L2. With L2 the
            # "relevance" reported below is unbounded and can go negative,
            # which makes a perfectly good hit look like a bad one.
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def search_knowledge_base(query: str, top_k: int = 4) -> dict[str, Any]:
    """Vector search over the corpus, newest-relevance first.

    An empty corpus returns an explicit error rather than an empty result set:
    "no chunks" and "nothing relevant" must not look the same to the agent,
    because only the first one means "stop and tell the farmer".
    """
    if not (query or "").strip():
        return {"error": "search_knowledge_base needs a non-empty query."}
    try:
        collection = get_collection()
        total = collection.count()
    except Exception as exc:  # noqa: BLE001
        return {"error": f"Knowledge base unavailable: {type(exc).__name__}: {exc}"}

    if total == 0:
        return {
            "error": (
                "The knowledge base is empty. Ingest the corpus with: "
                "cd backend && .venv/bin/python -m app.rag.ingest"
            )
        }

    try:
        wanted = max(1, min(int(top_k or 4), 8))
    except (TypeError, ValueError):
        wanted = 4

    try:
        result = collection.query(query_texts=[query], n_results=min(wanted, total))
    except Exception as exc:  # noqa: BLE001
        return {"error": f"Knowledge base query failed: {type(exc).__name__}: {exc}"}

    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]

    chunks = []
    for embedded, meta, distance in zip(documents, metadatas, distances):
        meta = meta or {}
        # Cosine distance lies in [0, 2]; map it to a 0-1 similarity so the
        # number shown in the trace means what a reader assumes it means.
        similarity = round(max(0.0, 1.0 - float(distance) / 2.0), 3)
        chunks.append(
            {
                "source": meta.get("source"),
                "section": meta.get("heading") or None,
                "chunk_index": meta.get("chunk"),
                "relevance": similarity,
                # The stored body, without the provenance prefix that was
                # added purely to improve the embedding.
                "text": meta.get("text") or embedded,
            }
        )
    return {
        "query": query,
        "retrieved_chunks": chunks,
        "corpus_chunks": total,
        "cite_as": sorted({c["source"] for c in chunks if c["source"]}),
    }


def kb_status() -> dict[str, Any]:
    """Corpus size and document list, for ``/api/health``."""
    try:
        collection = get_collection()
        total = collection.count()
    except Exception as exc:  # noqa: BLE001
        return {"ready": False, "chunks": 0, "reason": f"{type(exc).__name__}: {exc}"}
    sources: list[str] = []
    if total:
        try:
            stored = collection.get(include=["metadatas"])
            sources = sorted(
                {
                    (meta or {}).get("source")
                    for meta in (stored.get("metadatas") or [])
                    if (meta or {}).get("source")
                }
            )
        except Exception:  # noqa: BLE001 — a count is still useful on its own
            sources = []
    return {
        "ready": total > 0,
        "chunks": total,
        "documents": len(sources),
        "sources": sources,
        "collection": COLLECTION_NAME,
        "path": CHROMA_DIR,
        "embedding": "chroma default (local sentence-transformer, no API key)",
    }
