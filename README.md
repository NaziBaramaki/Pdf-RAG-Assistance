# 📄 PDF RAG Assistant

A production-ready **Retrieval-Augmented Generation (RAG)** web application that answers natural-language questions about *any* PDF corpus you give it — grounded strictly in your own documents.

Drop PDFs into `data/`, run one indexing command, and get a self-hosted question-answering interface over them. Built with **FastAPI**, **ChromaDB**, **LangChain**, and **OpenRouter**, and shipped as a single **Docker** container.

> The repository ships with one sample document so the project runs end-to-end out of the box. It is a sample, not a dependency — replace it with your own corpus and nothing else needs to change.

---

## Table of Contents

- [Overview](#overview)
- [Use Cases](#use-cases)
- [Features](#features)
- [Architecture](#architecture)
  - [System Flow Diagram](#system-flow-diagram)
  - [Request Sequence](#request-sequence)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Configuration](#configuration)
- [Getting Started](#getting-started)
  - [Option A — Docker (recommended)](#option-a--docker-recommended)
  - [Option B — Local development](#option-b--local-development)
- [Using Your Own Documents](#using-your-own-documents)
- [Usage](#usage)
- [API Reference](#api-reference)
- [How It Works](#how-it-works)
- [Tuning Guide](#tuning-guide)
- [Operations](#operations)
- [Troubleshooting](#troubleshooting)
- [Security Notes](#security-notes)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)
- [Acknowledgements](#acknowledgements)

---

## Overview

Large language models hallucinate when asked about narrow, private, or recent material they were never trained on. This project solves that by constraining the model to a knowledge base you control.

The pipeline splits your PDFs into overlapping chunks, embeds them into a persistent **Chroma** vector store, and at query time retrieves the most semantically similar passages and injects them into the system prompt. The LLM is explicitly instructed to answer **only** from the supplied context.

The result is a lightweight, self-hosted assistant that gives traceable, source-grounded answers over any document set — technical manuals, research papers, policy handbooks, legal contracts, product documentation, or internal wikis exported to PDF.

**Domain-agnostic by design.** Nothing in the retrieval or generation logic assumes a subject area. Swapping domains means replacing the files in `data/`, re-running the indexer, and editing two strings of UI copy.

---

## Demo

<p align="center">
  <img src="assets\rag-demo.gif" alt="Description of GIF">
</p>

---


## Use Cases

| Corpus | Example questions |
|---|---|
| 📚 Research papers | *"What evaluation metrics did the authors report?"* |
| 📋 Company handbooks & SOPs | *"What is the process for requesting parental leave?"* |
| ⚖️ Contracts & policy documents | *"What are the termination conditions?"* |
| 🔧 Technical manuals | *"What torque spec applies to the mounting bolts?"* |
| 🏥 Clinical or regulatory guidelines | *"What are the documented contraindications?"* |
| 🎓 Course material & textbooks | *"Explain the derivation in chapter 4."* |
| 🌱 Reference guides *(bundled sample)* | *"What are the benefits of composting?"* |

---

## Features

| | |
|---|---|
| 📄 **Bulk PDF ingestion** | Loads every PDF in `data/` recursively via LangChain's `PyPDFDirectoryLoader` |
| 🧩 **Domain-agnostic pipeline** | No hardcoded subject logic — the corpus alone determines the domain |
| ✂️ **Recursive chunking** | Configurable chunk size and overlap preserve semantic continuity across boundaries |
| 🧠 **Local embeddings** | Chroma's built-in `all-MiniLM-L6-v2` — no embedding API costs, no document content leaving the container |
| 💾 **Persistent vector store** | ChromaDB on disk, survives container restarts via a bind mount |
| 🔁 **Idempotent indexing** | Deterministic chunk IDs + `upsert` means re-running ingestion never duplicates records |
| ⚡ **Async API** | FastAPI with automatic OpenAPI docs at `/docs` |
| 🎨 **Server-rendered UI** | Jinja2 template + vanilla JS — zero frontend build step |
| 🔌 **Provider-agnostic LLM** | OpenAI-compatible client pointed at OpenRouter; swap models with one env var |
| 🐳 **Containerised** | Single `Dockerfile`, slim Python base, reproducible builds |

---

## Architecture

The system has two decoupled phases: an **offline ingestion pipeline** (run once, or whenever the corpus changes) and an **online query pipeline** (per user request).

### System Flow Diagram

```mermaid
flowchart TB
    subgraph INGEST["🔨 Phase 1 — Offline Ingestion (fill_db.py)"]
        direction TB
        A1["📁 data/<br/>your PDF corpus"] --> A2["PyPDFDirectoryLoader<br/><i>load PDFs → Documents</i>"]
        A2 --> A3["RecursiveCharacterTextSplitter<br/><i>chunk_size · chunk_overlap</i>"]
        A3 --> A4["Assign IDs + metadata<br/><i>ID0, ID1, … + source/page</i>"]
        A4 --> A5["all-MiniLM-L6-v2<br/><i>embed chunks → 384-d vectors</i>"]
        A5 --> A6[("💾 chroma_db/<br/>persistent<br/>collection")]
    end

    subgraph QUERY["⚡ Phase 2 — Online Query (app.py + ask.py)"]
        direction TB
        B1["👤 User question"] --> B2["🌐 Browser UI<br/><i>templates/index.html</i>"]
        B2 -->|"POST /ask<br/>{question}"| B3["FastAPI endpoint"]
        B3 --> B4["ask_rag()"]
        B4 -->|"embed query"| B5["🔍 Similarity search<br/><i>collection.query(n_results)</i>"]
        B5 --> B6["📋 Build grounded prompt<br/><i>system: 'answer only from<br/>provided knowledge'</i>"]
        B6 --> B7["🤖 OpenRouter<br/><i>chat.completions</i>"]
        B7 --> B8["✅ JSON {answer}"]
        B8 --> B2
    end

    A6 -.->|"read at query time"| B5

    style INGEST fill:#1f2937,stroke:#4b5563,color:#e5e7eb
    style QUERY fill:#1f2937,stroke:#4b5563,color:#e5e7eb
    style A6 fill:#065f46,stroke:#10b981,color:#ecfdf5
    style B7 fill:#7c2d12,stroke:#f97316,color:#fff7ed
```

### Request Sequence

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant UI as Browser<br/>(index.html + script.js)
    participant API as FastAPI<br/>(app.py)
    participant RAG as ask_rag()<br/>(ask.py)
    participant DB as ChromaDB<br/>(chroma_db/)
    participant LLM as OpenRouter

    U->>UI: Types question, clicks "Ask"
    UI->>API: POST /ask · {"question": "..."}
    API->>API: Validate via Pydantic (Question)
    API->>RAG: ask_rag(question)
    RAG->>DB: query(query_texts, n_results)
    Note over DB: Query embedded locally with<br/>all-MiniLM-L6-v2, then ANN search
    DB-->>RAG: Top-k chunks + metadata
    RAG->>RAG: Inject chunks into system prompt
    RAG->>LLM: chat.completions.create(...)
    LLM-->>RAG: Grounded completion
    RAG-->>API: answer (str)
    API-->>UI: 200 · {"answer": "..."}
    UI->>U: Renders answer panel
```

### Swapping Domains

```mermaid
flowchart LR
    S1["1️⃣ Replace files<br/>in data/"] --> S2["2️⃣ Delete<br/>chroma_db/"]
    S2 --> S3["3️⃣ Run<br/>fill_db.py"]
    S3 --> S4["4️⃣ Edit UI copy<br/>in index.html"]
    S4 --> S5["✅ New domain<br/>assistant"]

    style S5 fill:#065f46,stroke:#10b981,color:#ecfdf5
```

---

## Tech Stack

| Layer | Technology | Role |
|---|---|---|
| Web framework | **FastAPI** | Async HTTP API + routing |
| ASGI server | **Uvicorn** | Production server process |
| Templating | **Jinja2** | Server-side rendering of `index.html` |
| Validation | **Pydantic** | Request-body schema (`Question`) |
| Document loading | **LangChain Community** (`PyPDFDirectoryLoader`) | PDF → `Document` objects |
| Chunking | **LangChain Text Splitters** | Recursive character splitting |
| Vector DB | **ChromaDB** (`PersistentClient`) | Embedding storage + similarity search |
| Embeddings | **all-MiniLM-L6-v2** (Chroma default, ONNX) | 384-dimensional local embeddings |
| LLM gateway | **OpenAI SDK** → **OpenRouter** | Model-agnostic chat completions |
| Config | **python-dotenv** | `.env` loading |
| Runtime | **Python 3.11-slim** / **Docker** | Reproducible container |

---

## Project Structure

```
RAG/
├── chroma_db/                  # Persistent vector store (generated)
│   ├── <uuid>/                 #   HNSW index segments
│   └── chroma.sqlite3          #   Metadata + documents
├── data/                       # 📌 Your PDF corpus goes here
│   └── *.pdf                   #   Ships with one sample document
├── static/                     # Client assets (served at /static)
│   ├── script.js               #   Fetch → POST /ask → render answer
│   └── style.css               #   UI styling
├── templates/
│   └── index.html              # Jinja2 page shell (title/subtitle copy)
├── .dockerignore               # Build-context exclusions
├── .env                        # Secrets (NOT committed)
├── app.py                      # FastAPI app — routes & static mounting
├── ask.py                      # Retrieval + prompt assembly + LLM call
├── fill_db.py                  # One-off ingestion / indexing script
├── Dockerfile                  # Container definition
├── requirements.txt            # Pinned Python dependencies
└── README.md
```

Only two directories are domain-specific: **`data/`** (your source documents) and **`templates/index.html`** (the heading text shown to users). Everything else is reusable as-is.

---

## Prerequisites

- **Docker** 20.10+ (for the containerised path), **or** **Python** 3.11+ (for local development)
- An **OpenRouter API key** — create one free at [openrouter.ai/keys](https://openrouter.ai/keys)
- ~500 MB disk for the image, plus corpus-dependent space for `chroma_db/`

---

## Configuration

Create a `.env` file in the project root:

```dotenv
# Required — OpenRouter authentication
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

Recommended additions if you externalise the currently-hardcoded values in `fill_db.py` and `ask.py` — this is what makes the project reusable across projects without touching code:

```dotenv
# Optional — override defaults
OPENROUTER_MODEL=openrouter/auto      # any OpenRouter model slug
DATA_PATH=data
CHROMA_PATH=chroma_db
COLLECTION_NAME=documents
CHUNK_SIZE=800
CHUNK_OVERLAP=100
TOP_K=4
```

| Variable | Required | Description |
|---|:---:|---|
| `OPENROUTER_API_KEY` | ✅ | API key for OpenRouter |
| `OPENROUTER_MODEL` | ➖ | Model slug used for generation |
| `DATA_PATH` | ➖ | Directory scanned for source PDFs |
| `CHROMA_PATH` | ➖ | On-disk location of the vector store |
| `COLLECTION_NAME` | ➖ | Chroma collection name — must match between `fill_db.py` and `ask.py` |
| `CHUNK_SIZE` | ➖ | Characters per chunk |
| `CHUNK_OVERLAP` | ➖ | Character overlap between adjacent chunks |
| `TOP_K` | ➖ | Number of chunks retrieved per query |

> ⚠️ **Never commit `.env`.** Add it to both `.gitignore` and `.dockerignore`.

> ℹ️ The collection name is currently a literal string in both `fill_db.py` and `ask.py`. If you change it in one file, change it in the other — a mismatch raises a "collection does not exist" error at query time.

### `requirements.txt`

```
fastapi
uvicorn[standard]
jinja2
pydantic
python-dotenv
chromadb
openai
langchain-community
langchain-text-splitters
pypdf
```

> Pin exact versions (`pip freeze > requirements.txt`) before deploying to production so builds stay reproducible.

---

## Getting Started

### Option A — Docker (recommended)

**1. Build the index** — the vector store must exist before the container starts, since `fill_db.py` is not part of the runtime path:

```bash
pip install -r requirements.txt
python fill_db.py
```

**2. Build the image:**

```bash
docker build -t rag-app .
```

**3. Run the container**, mounting `chroma_db/` so the index persists on the host and can be rebuilt without a new image:

<details open>
<summary><b>PowerShell (Windows)</b></summary>

```powershell
docker run -d `
  -p 8000:8000 `
  --env-file .env `
  -v "${PWD}\chroma_db:/app/chroma_db" `
  --name my-rag-container `
  rag-app
```
</details>

<details>
<summary><b>Bash (Linux / macOS)</b></summary>

```bash
docker run -d \
  -p 8000:8000 \
  --env-file .env \
  -v "$(pwd)/chroma_db:/app/chroma_db" \
  --name my-rag-container \
  rag-app
```
</details>

**4. Verify and open:**

```bash
docker ps
docker logs -f my-rag-container
```

Navigate to **http://localhost:8000**

### Option B — Local development

```bash
# 1. Environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Index the corpus
python fill_db.py

# 3. Serve with hot reload
uvicorn app:app --reload --port 8000
```

### Optional — `docker-compose.yml`

For a shorter run command:

```yaml
services:
  rag-app:
    build: .
    container_name: my-rag-container
    ports:
      - "8000:8000"
    env_file:
      - .env
    volumes:
      - ./chroma_db:/app/chroma_db
      - ./data:/app/data
    restart: unless-stopped
```

```bash
docker compose up -d --build
```

---

## Using Your Own Documents

Adapting the assistant to a new domain takes about a minute.

**1. Replace the corpus**

```bash
rm data/*.pdf              # remove the bundled sample
cp /path/to/your/*.pdf data/
```

Subdirectories are supported — `PyPDFDirectoryLoader` walks the tree.

**2. Clear the old index**

```bash
rm -rf chroma_db/
```

This step matters. Chunks from the previous corpus persist otherwise, and stale passages will surface in retrieval alongside your new material.

**3. Re-index**

```bash
python fill_db.py
```

Ingestion time scales with total page count; a few hundred pages typically completes in well under a minute on CPU.

**4. Update the UI copy**

Edit the heading and subtitle in `templates/index.html` so the interface reflects the new domain:

```html
<h1>📄 Your Assistant Name</h1>
<p>Ask anything about your document set.</p>
```

**5. Rename the collection (recommended)**

Change the collection name in **both** `fill_db.py` and `ask.py` to something meaningful for the new corpus. This keeps multiple indexes distinguishable if you later run several assistants from one Chroma directory.

**6. Restart**

```bash
docker restart my-rag-container
```

The bind mount picks up the rebuilt index automatically — no image rebuild needed unless application code changed.

> **Adding to an existing corpus** rather than replacing it? Skip step 2 and just re-run `fill_db.py`. Note that sequential chunk IDs (`ID0`, `ID1`, …) are position-dependent, so inserting documents can overwrite unrelated chunks. See the [Tuning Guide](#tuning-guide) for a stable ID scheme that makes incremental indexing safe.

---

## Usage

**Web interface** — open `http://localhost:8000`, type a question, click **Ask**.

**Interactive API docs** — FastAPI auto-generates them at `http://localhost:8000/docs`.

**cURL:**

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Summarise the key requirements described in the document."}'
```

---

## API Reference

### `GET /`

Renders the chat interface.

| | |
|---|---|
| **Response** | `200 OK` · `text/html` |

### `POST /ask`

Runs the RAG pipeline against a question.

**Request body**

```json
{
  "question": "string"
}
```

**Response** — `200 OK`

```json
{
  "answer": "string"
}
```

**Errors**

| Status | Cause |
|---|---|
| `422 Unprocessable Entity` | Missing or malformed `question` field |
| `500 Internal Server Error` | Collection not found, or upstream LLM failure |

### `GET /static/{path}`

Serves CSS and JS assets.

---

## How It Works

### Phase 1 — Ingestion (`fill_db.py`)

1. **Load** — `PyPDFDirectoryLoader` walks `data/` and produces one `Document` per PDF page, carrying `source` and `page` metadata.
2. **Split** — `RecursiveCharacterTextSplitter` breaks pages into overlapping chunks. It splits on paragraph → line → word → character in that order, so it prefers natural boundaries; the overlap prevents a fact that straddles a chunk edge from being lost.
3. **Identify** — each chunk receives a sequential ID (`ID0`, `ID1`, …), and page-level metadata is carried forward for future citation support.
4. **Embed & store** — `collection.upsert()` sends chunks to Chroma, which embeds them locally with `all-MiniLM-L6-v2` and writes vectors, documents, and metadata to `chroma_db/`. Because `upsert` keys on ID, re-running overwrites rather than duplicates.

### Phase 2 — Retrieval & Generation (`ask.py`)

1. **Embed the query** with the same model, guaranteeing the query and corpus share a vector space.
2. **Search** — Chroma's HNSW index returns the nearest chunks by cosine distance.
3. **Ground the prompt** — retrieved text is injected into a system prompt that explicitly restricts the model to the supplied knowledge. This instruction is what suppresses hallucination, and it is deliberately domain-neutral so it works unchanged across corpora.
4. **Generate** — the OpenAI-compatible client calls OpenRouter and returns `choices[0].message.content`.

### Phase 3 — Serving (`app.py`)

FastAPI mounts `static/`, renders `templates/index.html` at `/`, validates the `POST /ask` body through the `Question` Pydantic model, and returns JSON that `script.js` renders into the answer panel.

---

## Tuning Guide

Defaults are tuned for small corpora. Adjust as your document set grows.

| Parameter | Location | Guidance |
|---|---|---|
| `chunk_size` | `fill_db.py` | The current `300` is aggressive. **800–1200** usually gives the model enough surrounding context to reason well. Smaller = more precise retrieval but more fragmented facts. Dense technical PDFs benefit from larger chunks. |
| `chunk_overlap` | `fill_db.py` | Keep at roughly 10–20 % of `chunk_size`. |
| `n_results` | `ask.py` | **The highest-leverage change here.** The current `1` returns a single short passage — often too little to answer fully. Raise to **4–6**. |
| Embedding model | Chroma default | `all-MiniLM-L6-v2` is fast and small. For higher recall on technical or domain-specific vocabulary, consider `BAAI/bge-small-en-v1.5` or an API embedding model. |
| LLM model | `ask.py` | Verify the slug against [openrouter.ai/models](https://openrouter.ai/models). Free-tier `:free` slugs are rate-limited; `openrouter/auto` picks a suitable model automatically. |
| Chunk IDs | `fill_db.py` | Sequential IDs shift if the corpus changes. Use `f"{chunk.metadata['source']}:{chunk.metadata['page']}:{i}"` for stable, collision-free re-indexing — this is what makes incremental ingestion safe. |
| System prompt | `ask.py` | Keep it domain-neutral. Add *"If the answer is not in the provided knowledge, say you don't know"* to reduce confident guessing on out-of-corpus questions. |

> After changing `chunk_size` or `chunk_overlap`, delete `chroma_db/` and re-run `fill_db.py` — mixed chunking strategies in one collection degrade retrieval quality.

---

## Operations

**Container lifecycle**

```bash
docker logs -f my-rag-container      # tail logs
docker stop my-rag-container         # stop
docker start my-rag-container        # restart
docker rm -f my-rag-container        # remove
docker exec -it my-rag-container sh  # shell inside
```

**Rebuild after code changes**

```bash
docker rm -f my-rag-container
docker build -t rag-app .
docker run -d -p 8000:8000 --env-file .env \
  -v "$(pwd)/chroma_db:/app/chroma_db" --name my-rag-container rag-app
```

**Suggested production hardening**

- Add a `GET /health` endpoint and a Docker `HEALTHCHECK` instruction
- Run as a non-root user (`RUN adduser --disabled-password app && USER app`)
- Put the container behind a reverse proxy (nginx / Traefik) for TLS
- Add rate limiting on `/ask` to control LLM spend
- Emit structured logs and remove the debug `print()` calls in `app.py`

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `ValueError: Collection ... does not exist` | Ingestion never ran, volume not mounted, or collection names differ between `fill_db.py` and `ask.py` | Run `python fill_db.py`, confirm `chroma_db/chroma.sqlite3` exists, verify both files use the same collection name |
| `AuthenticationError` / `401` | Key missing or not passed into the container | Check `.env` contains `OPENROUTER_API_KEY`; confirm `--env-file .env` is present |
| Answers ignore obvious facts in the PDFs | `n_results` too low, chunks too small | Raise `n_results` to 4–6 and increase `chunk_size` |
| Answers cite the wrong document | Stale chunks from a previous corpus | Delete `chroma_db/` and re-index |
| Empty or garbled retrieved text | Scanned/image-only PDF with no text layer | Pre-process with OCR (e.g. `ocrmypdf`) before ingestion |
| `404` on `/static/style.css` | `static/` missing from the image | Ensure `.dockerignore` doesn't exclude `static/`; rebuild |
| Slow first request | ONNX embedding model downloading on cold start | Bake the model into the image, or accept the one-time cost |
| Port already allocated | Another process on 8000 | Map a different host port: `-p 8080:8000` |
| Ingestion very slow on large corpora | CPU embedding of thousands of chunks | Expected; batch overnight, or use a GPU-backed embedding service |

---

## Security Notes

> These are known gaps in the current build — worth closing before any public deployment, and especially before indexing confidential documents.

1. **`.env` is copied into the image.** The Dockerfile's `COPY . .` bakes secrets into a layer that anyone with the image can extract. Add `.env` to `.dockerignore` and rely solely on `--env-file` at runtime.
2. **`data/` and `chroma_db/` are also baked in.** If your corpus is sensitive, the image itself becomes a distributable copy of it. Exclude both via `.dockerignore` and supply them through bind mounts.
3. **Retrieved content is sent to a third-party LLM.** OpenRouter forwards prompts to upstream providers. For confidential corpora, point the OpenAI client at a self-hosted endpoint (Ollama, vLLM, LM Studio) instead — only the `base_url` changes.
4. **No input limits on `/ask`.** Add a `max_length` constraint to the Pydantic field and per-IP rate limiting to prevent prompt-injection probing and cost abuse.
5. **No output sanitisation.** If `script.js` uses `innerHTML`, switch to `textContent` to eliminate XSS via model output.
6. **CORS is unconfigured.** Add `CORSMiddleware` with an explicit origin allowlist if a separate frontend will call this API.

Suggested `.dockerignore`:

```gitignore
.env
chroma_db/
data/
__pycache__/
*.pyc
.venv/
.git/
.idea/
README.md
```

---

## Roadmap

- [ ] Return source citations (filename + page) alongside each answer
- [ ] Support additional formats — DOCX, TXT, HTML, Markdown
- [ ] Stable content-hash chunk IDs for safe incremental indexing
- [ ] Stream responses token-by-token via Server-Sent Events
- [ ] Multi-turn conversation memory
- [ ] Hybrid search (BM25 + dense vectors) with a cross-encoder re-ranker
- [ ] Multi-collection support — switch corpora from the UI
- [ ] Upload endpoint for adding documents without a shell
- [ ] `GET /health` endpoint and Docker healthcheck
- [ ] Evaluation harness (RAGAS: faithfulness, answer relevancy, context precision)
- [ ] CI pipeline for lint, tests, and image build

---

## Contributing

```bash
git checkout -b feature/your-feature
# make changes
git commit -m "feat: add your feature"
git push origin feature/your-feature
```

Open a pull request describing the change and how you verified it.

---

## License

Released under the MIT License. See [`LICENSE`](LICENSE) for details.

> Documents placed in `data/` retain their original licence and copyright. The application code is MIT-licensed; your corpus is not covered by it. Review the terms of any third-party document before redistributing it with this repository.

---

## Acknowledgements

- **[ChromaDB](https://www.trychroma.com/)** — embedded vector database
- **[LangChain](https://www.langchain.com/)** — document loading and text splitting
- **[FastAPI](https://fastapi.tiangolo.com/)** — web framework
- **[OpenRouter](https://openrouter.ai/)** — unified LLM gateway
- **[Sentence-Transformers](https://www.sbert.net/)** — `all-MiniLM-L6-v2` embedding model
- **[pypdf](https://pypdf.readthedocs.io/)** — PDF text extraction
