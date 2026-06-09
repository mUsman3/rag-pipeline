"""
query.py — Ask questions against the Qdrant k8s knowledge base

Pipeline per question:
  1. Embed the question (nomic-embed-text)
  2. Vector search in Qdrant → top-k most similar chunks
  3. Stuff chunks into a grounded prompt
  4. Generate answer with llama3.2
"""

import requests
from qdrant_client import QdrantClient

# ── Config ──────────────────────────────────────────────
OLLAMA_URL       = "http://localhost:11434"
EMBED_MODEL      = "nomic-embed-text"
CHAT_MODEL       = "llama3.2:latest"
QDRANT_URL       = "http://localhost:6333"
COLLECTION       = "k8s_playbooks"
TOP_K            = 3     # how many chunks to retrieve
SCORE_THRESHOLD  = 0.60  # below this → not relevant enough, skip LLM call
# ────────────────────────────────────────────────────────


def embed(text: str) -> list[float]:
    """Embed a single string → vector."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": [text]},
    )
    resp.raise_for_status()
    return resp.json()["embeddings"][0]


def retrieve(question: str, client: QdrantClient) -> list[dict]:
    """
    Embed the question, search Qdrant for the TOP_K closest chunks,
    then drop anything below SCORE_THRESHOLD.
    WHY threshold? Qdrant always returns TOP_K results even when nothing
    is relevant — the threshold is what turns low-confidence hits into
    an empty list, which stops the LLM from hallucinating an answer.
    """
    vector = embed(question)

    hits = client.query_points(
        collection_name=COLLECTION,
        query=vector,
        limit=TOP_K,
        with_payload=True,
    )

    chunks = [
        {
            "text":   h.payload["text"],
            "source": h.payload["source"],
            "score":  round(h.score, 4),
        }
        for h in hits.points
    ]

    # Filter out low-confidence chunks
    chunks = [c for c in chunks if c["score"] >= SCORE_THRESHOLD]

    return chunks


def generate(question: str, chunks: list[dict]) -> str:
    """
    Build a grounded prompt from retrieved chunks and call llama3.2.
    WHY 'answer ONLY from context'? Forces the model to stay within the
    retrieved docs — prevents hallucination outside what we retrieved.
    """
    if not chunks:
        return "No relevant documents found. I can't answer this from the knowledge base."

    context = "\n\n".join(
        f"[Source: {c['source']}]\n{c['text']}"
        for c in chunks
    )

    resp = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": CHAT_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a Kubernetes assistant. "
                        "Answer ONLY from the provided context. "
                        "Cite the source filename when you use it. "
                        "If the answer isn't in the context, say so."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Context:\n{context}\n\nQuestion: {question}",
                },
            ],
            "stream": False,
            "options": {"num_ctx": 4096},
        },
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def ask(question: str, client: QdrantClient):
    """Full pipeline: retrieve → generate → print."""
    print(f"\n{'─' * 55}")
    print(f"Q: {question}")
    print(f"{'─' * 55}")

    chunks = retrieve(question, client)

    if not chunks:
        print(f"\nNo chunks above threshold ({SCORE_THRESHOLD}) — out of scope.")
        print("Answer:")
        print("No relevant documents found. I can't answer this from the knowledge base.")
        return

    print(f"\nRetrieved {len(chunks)} chunks:")
    for i, c in enumerate(chunks, 1):
        print(f"  [{i}] {c['source']}  (score: {c['score']})")
        print(f"       {c['text'][:80]}...")

    print("\nAnswer:")
    answer = generate(question, chunks)
    print(answer)


def main():
    client = QdrantClient(url=QDRANT_URL)

    print("=== K8s RAG — Interactive Query ===")
    print(f"Score threshold: {SCORE_THRESHOLD}  |  Top-K: {TOP_K}")
    print("Type a question, or 'quit' to exit.\n")

    while True:
        try:
            q = input("▶ ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            continue
        if q.lower() == "quit":
            break
        ask(q, client)


if __name__ == "__main__":
    main()