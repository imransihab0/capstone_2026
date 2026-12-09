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

import math
import re
from collections import Counter
from typing import Any

from ..config import CHROMA_DIR, IS_VERCEL, KB_DIR

COLLECTION_NAME = "agrisense_kb"

_client = None
_collection = None
_lexical_index: list[dict[str, Any]] | None = None
_lexical_idf: dict[str, float] = {}
_lexical_avgdl: float = 1.0


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9\u0980-\u09ff]+", (text or "").lower())


def _build_lexical_index() -> list[dict[str, Any]]:
    """Pure-Python section-aware index over ``backend/data/kb`` for serverless runtimes
    where ``chromadb`` + ``onnxruntime`` cannot fit inside a 250 MB function bundle."""
    global _lexical_index, _lexical_idf, _lexical_avgdl
    if _lexical_index is not None:
        return _lexical_index

    from .ingest import _chunk_markdown, _read, _split_long

    entries: list[dict[str, Any]] = []
    df: Counter[str] = Counter()
    total_len = 0

    files = (
        [p for p in sorted(KB_DIR.iterdir()) if p.suffix.lower() in (".md", ".txt", ".pdf")]
        if KB_DIR.is_dir()
        else []
    )
    for path in files:
        text = _read(path)
        is_md = path.suffix.lower() in (".md", ".txt")
        pairs = _chunk_markdown(text) if is_md else [("", c) for c in _split_long(text)]
        for index, (heading, body) in enumerate(pairs):
            # Mirror ingest._embedding_text weighting by repeating filename + heading tokens.
            searchable = f"{path.stem.replace('_', ' ')} {heading} {heading} {body}"
            tokens = _tokenize(searchable)
            if not tokens:
                continue
            tf = Counter(tokens)
            for term in tf:
                df[term] += 1
            total_len += len(tokens)
            entries.append(
                {
                    "source": path.name,
                    "section": heading or None,
                    "chunk_index": index,
                    "text": body,
                    "tf": tf,
                    "len": len(tokens),
                }
            )

    n_docs = max(len(entries), 1)
    _lexical_idf = {
        term: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))
        for term, freq in df.items()
    }
    _lexical_avgdl = total_len / n_docs if entries else 1.0
    _lexical_index = entries
    return entries


def _lexical_search(query: str, top_k: int) -> dict[str, Any]:
    entries = _build_lexical_index()
    if not entries:
        return {"error": f"Knowledge base is empty: no documents found in {KB_DIR}."}

    q_tokens = _tokenize(query)
    if not q_tokens:
        return {"error": "search_knowledge_base needs a non-empty query."}

    k1, b = 1.5, 0.75
    scored: list[tuple[float, dict[str, Any]]] = []
    for entry in entries:
        score = 0.0
        dl = entry["len"]
        tf = entry["tf"]
        for term in q_tokens:
            freq = tf.get(term, 0)
            if not freq:
                continue
            idf = _lexical_idf.get(term, 0.0)
            denom = freq + k1 * (1.0 - b + b * (dl / _lexical_avgdl))
            score += idf * (freq * (k1 + 1.0)) / denom
        if score > 0:
            scored.append((score, entry))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    top = scored[:top_k]
    max_score = top[0][0] if top else 1.0
    chunks = [
        {
            "source": entry["source"],
            "section": entry["section"],
            "chunk_index": entry["chunk_index"],
            "relevance": round(min(0.99, score / max_score), 3) if max_score else 0.0,
            "text": entry["text"],
        }
        for score, entry in top
    ]
    return {
        "query": query,
        "retrieved_chunks": chunks,
        "corpus_chunks": len(entries),
        "cite_as": sorted({c["source"] for c in chunks if c["source"]}),
    }


def _lexical_status() -> dict[str, Any]:
    entries = _build_lexical_index()
    sources = sorted({e["source"] for e in entries})
    return {
        "ready": len(entries) > 0,
        "chunks": len(entries),
        "documents": len(sources),
        "sources": sources,
        "collection": COLLECTION_NAME,
        "path": str(KB_DIR),
        "embedding": "BM25 lexical retriever over official KB (serverless)",
    }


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
        wanted = max(1, min(int(top_k or 4), 8))
    except (TypeError, ValueError):
        wanted = 4

    try:
        collection = get_collection()
        total = collection.count()
    except ModuleNotFoundError:
        return _lexical_search(query, wanted)
    except Exception as exc:  # noqa: BLE001
        if IS_VERCEL:
            return _lexical_search(query, wanted)
        return {"error": f"Knowledge base unavailable: {type(exc).__name__}: {exc}"}

    if total == 0:
        if IS_VERCEL:
            return _lexical_search(query, wanted)
        return {
            "error": (
                "The knowledge base is empty. Ingest the corpus with: "
                "cd backend && .venv/bin/python -m app.rag.ingest"
            )
        }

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
    except ModuleNotFoundError:
        return _lexical_status()
    except Exception as exc:  # noqa: BLE001
        if IS_VERCEL:
            return _lexical_status()
        return {"ready": False, "chunks": 0, "reason": f"{type(exc).__name__}: {exc}"}
    if total == 0 and IS_VERCEL:
        return _lexical_status()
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
