# AI Codebase Assistant

Production-grade RAG + Agentic AI for understanding and reasoning over real-world codebases.

## Stack

| Layer | Tech |
|---|---|
| Backend | FastAPI + Python 3.11 |
| Frontend | Next.js 14 + TypeScript |
| Database | MongoDB (metadata + chunks) |
| Vector DB | ChromaDB or FAISS |
| Cache | Redis |
| Embeddings | Sentence Transformers |
| LLM | OpenAI GPT-4o or Claude |

## Quick Start

### 1. Configure environment

```bash
cp backend/.env.example backend/.env
# Edit backend/.env — add OPENAI_API_KEY at minimum
```

### 2. Run with Docker

```bash
docker-compose up --build
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

### 3. Run locally (dev)

**Backend:**
```bash
cd backend
python -m venv venv && source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

## Architecture

```
backend/
  app/
    ingestion/     # GitHub loader, file parser (AST-based chunking)
    embeddings/    # Sentence Transformer embedder + ChromaDB/FAISS store
    rag/           # Retriever + LLM client
    agent/         # Intent classifier, entity extractor, tool orchestrator
    analysis/      # Static analyzer (unused vars, bare except, etc.)
    api/           # FastAPI routes: /upload-repo /index-code /chat /search /analyze
    db/            # MongoDB + Redis clients

frontend/
  src/
    app/           # Next.js app router
    components/    # ChatPanel, FileExplorer, CodePreview, SearchPanel, RepoManager
    lib/           # API client (axios), Zustand store
```

## API Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/api/upload-repo` | Upload code files |
| POST | `/api/index-code` | Index GitHub repo |
| GET | `/api/repo/{id}/status` | Indexing status |
| GET | `/api/repo/{id}/files` | List files |
| POST | `/api/chat` | RAG chat with agent |
| POST | `/api/search` | Semantic code search |
| POST | `/api/analyze` | Static analysis |
| POST | `/api/analyze/bugs` | AI bug detection |
| GET | `/api/analyze/{id}/summary` | Repo summary |

## Agent Tools

The agent automatically selects the right tool based on query intent:

- `search_code` — semantic vector search
- `summarize_file` — file-level summary via LLM
- `explain_function` — function explanation
- `detect_bugs` — AI-powered bug detection
- `suggest_refactor` — refactoring suggestions
- `list_files` — enumerate repository files
- `get_dependencies` — extract imports/dependencies

## Features

- AST-based chunking (functions/classes, not random splits)
- Intent classification (explain, debug, optimize, search, summarize)
- Entity extraction (file names, function names)
- Conversation history with session management
- Redis caching for frequent queries
- Static analysis (unused variables, bare except, mutable defaults, var usage)
- File tree explorer with syntax-highlighted code preview
- Relevance scores on retrieved chunks
