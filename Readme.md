# K8s RAG POC

A minimal Retrieval-Augmented Generation pipeline using **Qdrant** as a vector database, **Ollama** for embeddings and generation, and **OpenWebUI** as the chat interface.

Built as a learning POC — every step is commented to explain the *why*, not just the *what*.

---

## Architecture

```
INGESTION (run once)
────────────────────────────────────────────────────────
Markdown docs → Chunker → nomic-embed-text → Qdrant
(5 files)       400 chars   (768-dim vectors)  (persisted)
                80 overlap

QUERY (every user message)
────────────────────────────────────────────────────────
User (OpenWebUI) → Pipeline → Embed question → Qdrant search
                                                    ↓
                                          Score threshold (≥ 0.60)
                                          ↓               ↓
                                       chunks          no chunks
                                          ↓               ↓
                                    llama3.2          refuse
                                    grounded
                                          ↓
                                    Answer + sources → User
```

---
![alt text](image.png)
## Stack

| Component | Purpose |
|---|---|
| Qdrant | Vector database — stores and searches 768-dim embeddings |
| nomic-embed-text | Embedding model — converts text to vectors |
| llama3.2 | Chat model — generates grounded answers |
| Ollama | Runs both models locally |
| OpenWebUI | Chat interface |
| Pipelines container | Connects OpenWebUI to custom Python RAG logic |

---

## Prerequisites

- Docker
- Python 3.10+
- Ollama with `nomic-embed-text` and `llama3.2` pulled

```bash
ollama pull nomic-embed-text
ollama pull llama3.2
```

---

## Setup

```bash
# 1. Start Qdrant
docker run -d --name qdrant -p 6333:6333 -v qdrant-data:/qdrant/storage qdrant/qdrant

# 2. Install Python deps
pip install qdrant-client requests

# 3. Ingest documents
python3 ingest.py

# 4. (Optional) Test via terminal
python3 query.py
```

---

## OpenWebUI Integration

```bash
# Start Pipelines container (must be on same Docker network as OpenWebUI)
docker run -d \
  --name pipelines \
  --network bridge \
  -p 9099:9099 \
  -v pipelines-data:/app/pipelines \
  ghcr.io/open-webui/pipelines:main

# Install qdrant-client inside the container
docker exec pipelines pip install qdrant-client
docker restart pipelines
```

Then in OpenWebUI:
1. **Settings → Connections** → add OpenAI-compatible connection
   - URL: `http://<pipelines-container-ip>:9099`
   - Key: `0p3n-w3bu!`
2. **Settings → Pipelines** → upload `k8s_rag_pipeline.py`
3. Start a new chat → select **K8s RAG Pipeline** as the model

---

## Project Structure

```
.
├── docs/
│   ├── 01_cluster_setup.md
│   ├── 02_pod_troubleshooting.md
│   ├── 03_scaling.md
│   ├── 04_networking.md
│   └── 05_rbac.md
├── ingest.py               # Load → chunk → embed → store in Qdrant
├── query.py                # Interactive terminal query loop
├── k8s_rag_pipeline.py     # OpenWebUI pipeline class
└── README.md
```

---

## Key concepts

**Why Qdrant?**
Documents are stored once as vectors. At query time, Qdrant finds the closest vectors to the question — no keyword matching, pure semantic similarity.

**Why a score threshold?**
Qdrant always returns results even when nothing is relevant. Without a threshold, the LLM hallucinates answers for out-of-scope questions. Dropping chunks below `0.60` cosine similarity stops the LLM call entirely.

**Why "answer only from context"?**
The system prompt constrains the LLM to the retrieved chunks. This prevents hallucination beyond what was actually retrieved and forces source citation.

---

## Try these queries

```
# In scope — should retrieve and answer
My pod is in CrashLoopBackOff, what do I do?
How do I set up autoscaling?
How do I restrict traffic between pods?
How do I give a pod read-only access to the API?

# Out of scope — should refuse cleanly
How do I deploy a Helm chart?
What is Istio?
```

---

## What's next

- [ ] Incremental ingestion (update only changed docs)
- [ ] Metadata filtering (tag chunks by topic)
- [ ] RBAC (role-based chunk access)
- [ ] Reranker (cross-encoder for better relevance)
- [ ] Larger document set (test with 10k+ chunks)