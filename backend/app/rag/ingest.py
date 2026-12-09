"""Build the Agrisense knowledge base from the official agronomy corpus.

    cd backend && .venv/bin/python -m app.rag.ingest

Documents live in ``backend/data/kb`` as Markdown, plain text, or PDF. Each run
rebuilds the collection from scratch, which also discards any unverified
web-search chunks the agent cached during a session — so the vetted corpus can
never be permanently polluted by a web lookup.

Two decisions here carry most of the retrieval quality:

**Section-aware chunking.** A Markdown ``##`` section is one crop's complete
entry: its nutrient dose *and* the split timing that makes the dose meaningful.
Splitting mid-section would let the agent retrieve a dose with no schedule, so
sections are kept whole and only oversized ones are windowed.

**Heading-prefixed embeddings.** Each chunk is embedded with its document name
and section heading prepended. Without this, a query for "boro rice urea dose"
competes against nine near-identical fertilizer tables whose bodies are mostly
numbers, and the crop name in the heading is the only strong signal.
"""

from __future__ import annotations

from pathlib import Path

from ..config import KB_DIR
from .store import COLLECTION_NAME, get_collection

#: Characters per chunk for oversized sections and non-Markdown sources.
CHUNK_SIZE = 1200
OVERLAP = 150
#: Below this, a fragment carries no usable information.
MIN_CHUNK_CHARS = 40


def _split_long(text: str) -> list[str]:
    """Sliding window over text too large for one chunk."""
    text = " ".join(text.split())
    if len(text) <= CHUNK_SIZE:
        return [text] if len(text) > MIN_CHUNK_CHARS else []
    chunks, cursor = [], 0
    step = CHUNK_SIZE - OVERLAP
    while cursor < len(text):
        chunks.append(text[cursor : cursor + CHUNK_SIZE])
        cursor += step
    return chunks


def _heading_of(section: str) -> str:
    """The ``## `` heading of a section, if it has one."""
    first = section.lstrip().split("\n", 1)[0].strip()
    return first.lstrip("#").strip() if first.startswith("#") else ""


def _chunk_markdown(text: str) -> list[tuple[str, str]]:
    """Split Markdown into ``(heading, body)`` pairs, one per ``##`` section."""
    if "## " not in text:
        return [("", chunk) for chunk in _split_long(text)]
    parts = text.split("\n## ")
    out: list[tuple[str, str]] = []
    for index, part in enumerate(parts):
        section = part if index == 0 else "## " + part
        heading = _heading_of(section)
        for chunk in _split_long(section):
            out.append((heading, chunk))
    return out


def _read(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join((page.extract_text() or "") for page in PdfReader(str(path)).pages)
    return path.read_text(errors="ignore")


def _embedding_text(document: str, heading: str, body: str) -> str:
    """What actually gets embedded: provenance first, then the text.

    The retrieved ``text`` metadata stays clean — only the vector sees this
    prefix — so citations quote the source document, not our scaffolding.
    """
    label = f"Document: {document}"
    if heading:
        label += f" | Section: {heading}"
    return f"{label}\n{body}"


def main() -> int:
    collection = get_collection(create=True)

    existing = collection.get(include=[])
    if existing.get("ids"):
        collection.delete(ids=existing["ids"])

    documents: list[str] = []
    metadatas: list[dict] = []
    ids: list[str] = []

    files = [
        path
        for path in sorted(KB_DIR.iterdir())
        if path.suffix.lower() in (".md", ".txt", ".pdf")
    ]
    for path in files:
        text = _read(path)
        is_markdown = path.suffix.lower() in (".md", ".txt")
        pairs = _chunk_markdown(text) if is_markdown else [("", c) for c in _split_long(text)]
        for index, (heading, body) in enumerate(pairs):
            documents.append(_embedding_text(path.name, heading, body))
            metadatas.append(
                {
                    "source": path.name,
                    "chunk": index,
                    "heading": heading,
                    "text": body,
                }
            )
            ids.append(f"{path.name}-{index}")

    if not documents:
        print(f"No documents found in {KB_DIR}")
        return 1

    # Chroma caps a single add; batch to stay well inside it.
    batch = 128
    for start in range(0, len(documents), batch):
        collection.add(
            documents=documents[start : start + batch],
            metadatas=metadatas[start : start + batch],
            ids=ids[start : start + batch],
        )

    print(
        f"Ingested {len(documents)} chunks from {len(files)} documents "
        f"into '{COLLECTION_NAME}' (cosine space)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
