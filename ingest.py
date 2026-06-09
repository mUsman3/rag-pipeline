"""
ingest.py — Load docs → chunk → embed → store in Qdrant

Run once before query.py.
"""

import os, uuid, requests
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

# ── Config ──────────────────────────────────────────────
DOCS_DIR    = "./docs"
OLLAMA_URL  = "http://localhost:11434"
EMBED_MODEL = "nomic-embed-text"   # 768-dim vectors
QDRANT_URL  = "http://localhost:6333"
COLLECTION  = "k8s_playbooks"
CHUNK_SIZE  = 400   # characters
OVERLAP     = 80    # overlap keeps context across chunk boundaries
# ────────────────────────────────────────────────────────


def load_docs(directory: str) -> list[dict]:
    """Read every .md file in the docs folder."""
    docs = []
    for fname in sorted(os.listdir(directory)):
        if fname.endswith(".md"):
            path = os.path.join(directory, fname)
            with open(path) as f:
                docs.append({"filename": fname, "text": f.read()})
    return docs


def chunk(text: str) -> list[str]:
    """
    Split text into overlapping character windows.
    WHY overlap? A sentence that falls on a boundary still appears
    fully in one chunk, so retrieval won't miss half a thought.
    """
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start : start + CHUNK_SIZE].strip())
        start += CHUNK_SIZE - OVERLAP
    return [c for c in chunks if c]


def embed(texts: list[str]) -> list[list[float]]:
    """
    Send a batch of texts to Ollama, get back a list of vectors.
    WHY batch? One HTTP round-trip instead of N.
    """
    resp = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": texts},
    )
    resp.raise_for_status()
    return resp.json()["embeddings"]


def main():
    print("=== Ingestion Pipeline ===\n")

    # 1. Load documents from disk
    docs = load_docs(DOCS_DIR)
    print(f"Loaded {len(docs)} documents from {DOCS_DIR}/")

    # 2. Connect to Qdrant and (re)create the collection
    client = QdrantClient(url=QDRANT_URL)

    # Delete existing collection if present (clean slate on each ingest run)
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(
            size=768,                  # must match nomic-embed-text output dim
            distance=Distance.COSINE,  # cosine similarity for text embeddings
        ),
    )
    print(f"Collection '{COLLECTION}' ready (768-dim, cosine)\n")

    # 3. Chunk → embed → upsert, one document at a time
    total = 0
    for doc in docs:
        chunks  = chunk(doc["text"])
        vectors = embed(chunks)   # embed all chunks in one batch call

        points = [
            PointStruct(
                id=str(uuid.uuid4()),
                vector=vector,
                payload={
                    "text":    chunk_text,  # stored so we can show it at query time
                    "source":  doc["filename"],
                    "chunk_i": i,
                },
            )
            for i, (chunk_text, vector) in enumerate(zip(chunks, vectors))
        ]

        client.upsert(collection_name=COLLECTION, points=points)
        print(f"  {doc['filename']:<35} → {len(chunks)} chunks upserted")
        total += len(chunks)

    # 4. Sanity check
    info = client.get_collection(COLLECTION)
    print(f"\nDone — {info.points_count} total chunks in Qdrant")
    print("Run query.py to start asking questions.")


if __name__ == "__main__":
    main()