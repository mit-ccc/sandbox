# Forage Architecture Documentation

## Overview

Forage (FOra Retrieval-Augmented GEneration) is a semantic search engine that lets users query conversation data using natural language and get AI-powered analysis with citations. It is integrated into the CCC Sandbox as a standalone frontend app backed by async Flask/Celery APIs.

## Architecture Components

### Frontend (React)

- **Location**: `frontend/forage/src/`
- **Framework**: React (Vite) with Material-UI
- **State Management**: Custom hooks (`useAppState`, `useApi`)
- **Authentication**: Integrated with CCC Sandbox JWT auth system

### Backend (Flask + Celery)

- **Routes**: `backend/app/blueprints/forage/routes.py`
- **Services**: `backend/app/services/forage.py`, `forage_search_tasks.py`, `forage_processing_tasks.py`
- **Database**: PostgreSQL (via SQLAlchemy)
- **Search Engine**: FAISS for semantic similarity search
- **Task Queue**: Celery with Redis broker (interactive + background queues)

## Data Flow

### Search & Analysis Flow

1. User configures corpora, objective, subject, input scope, model, and optional date range in the frontend.
2. Frontend POSTs to `/api/forage/search` → backend enqueues `run_forage_search` Celery task and returns a `task_id` (HTTP 202).
3. Frontend polls `/api/forage/task/<task_id>` every 2 seconds until `status: completed`.
4. Search results are displayed in the left panel.
5. If input scope is not `search_only`, frontend POSTs to `/api/forage/analyze` → backend enqueues `run_forage_analysis` and returns a `task_id` (HTTP 202).
6. Frontend polls for analysis completion, then displays AI-generated analysis in the right panel with citation links.

### Corpus Processing Flow

1. Organization added → `process_organization()` creates corpus projects.
2. `sync_and_process_corpus()` is triggered, running snippet syncs in parallel (Celery chord).
3. For each conversation, `sync_conversation_snippets()` fetches speaker turns from the Cortico API and writes them to the database.
4. Once all syncs complete, `process_corpus()` calculates embeddings and builds the FAISS index.
5. Corpus is marked available when processing is complete.

## Frontend Structure

### Entry Points

- **`main.jsx`**: React root setup with `AuthProvider`, `ToastProvider`, and `QueryClient`.
- **`App.jsx`**: Orchestrates overall app state and search/analysis workflows. Key functions: `deriveCorpusInfo()`, `handleSearch()`. Manages result caching and email capture modal trigger.
- **`config.js`**: API base URL (`/api/forage`), supports dev and prod environments.
- **`constants.js`**: `LOGGED_IN_MODELS` (`o3`, `o1`, `gpt-4o`), `GUEST_MODELS` (`gpt-4o`), `INPUT_SCOPES` (4 analysis depth options), `OBJECTIVES` (8 predefined analysis goals), `CORPORA` (default corpus config with example queries), `ERROR_MESSAGES`.
- **`theme.js`**: Material-UI theme — primary `#007bff`, secondary `#28a745`, Futura/Jost/Roboto typography.

### Components

- **`SearchForm.jsx`**: Dual-mode form (predefined objective + subject, or custom objective). Shows search button with loading state and corpus count.
- **`Settings.jsx`**: Corpus multi-select (chips), input scope dropdown, model selector, date range picker.
- **`ResultsSection.jsx`**: Split layout — search results (left) with speaker turns, timestamps, playback links; AI analysis (right) with parsed markdown, interactive citation links, and download buttons (CSV and text).
- **`DatasetInfo.jsx`**: Expandable accordion showing corpus metadata table (name, conversation count, date range, availability).
- **`HelpSection.jsx`**: Expandable accordion explaining the 4-step RAG process.
- **`EmailCaptureModal.jsx`**: One-time email capture dialog with validation; tracks state in `localStorage`.
- **`Footer.jsx`**: Links to Terms and Bug Report form.
- **`Navigation.jsx`**: "Search & Analyze" and "Dataset Editor" buttons (only visible when authenticated; currently unused in main app).

### Hooks

- **`useAppState.js`**: Main state hook. Manages: `corpora` (loaded from API), `form` (selectedCorpora, objective, subject, customObjective, analysisInput, analysisModel, dateRange), `results` (searchResults, analysis, rerankedResults), `ui` (showHelp, currentPage). Exposes `computed` values (inputScope, model, userInput). Includes `transformConversationsToCorpora()` to convert API data to UI format.
- **`useApi.js`**: Generic async state hook returning `{ data, loading, error, execute, reset }`. Supports `onSuccess`/`onError` callbacks and data transforms.
- **`useDebounce.js`**: `useDebounce()` for values, `useDebouncedCallback()` for functions (default 500ms delay).

### Utilities

- **`api.js`**: API client. `apiFetch()` wrapper with error handling for 400/401/403/404/429/500+. `pollTask()` polls every 2s for up to 5 minutes. `searchAPI()`, `analyzeAPI()`, `getCorporaAPI()`, `captureEmailAPI()`, `downloadCsvAPI()`.
- **`errorHandler.js`**: `ApiError` class (statusCode, endpoint, details, timestamp). `handleApiError()` returns user-friendly messages. `getErrorInfo()` returns severity and retry info.
- **`download.js`**: `createDownload()` triggers browser file download. `downloadFile()` handles CSV (via API) and plain text.

## API Endpoints

| Method | Path                                    | Description                                                        |
| ------ | --------------------------------------- | ------------------------------------------------------------------ |
| `GET`  | `/api/forage/health`                    | Health check                                                       |
| `GET`  | `/api/forage/corpora`                   | List accessible corpora (public + user's private if authenticated) |
| `POST` | `/api/forage/search`                    | Enqueue search task → returns `task_id` (202)                      |
| `POST` | `/api/forage/analyze`                   | Enqueue analysis task → returns `task_id` (202)                    |
| `GET`  | `/api/forage/task/<task_id>`            | Poll task status (`pending`, `processing`, `completed`, `failed`)  |
| `POST` | `/api/forage/capture-email`             | Capture user email                                                 |
| `POST` | `/api/forage/download-csv`              | Convert results array to CSV string                                |
| `GET`  | `/api/forage/sync_public_conversations` | Trigger public conversation sync (auth required)                   |

### Authentication

- JWT bearer token from CCC Sandbox auth system.
- Public corpora accessible to all users (optional JWT).
- Private corpora and sync endpoint require authentication.

## Backend Services

### `forage.py` — Core Search Logic

- **Caching**: In-memory caches for corpus data, corpus info, and conversations.
- `load_data(corpus)`: Loads FAISS index, speaker turns, conversations, and speaker intros from the database.
- `run_query()`: Embeds user query, runs FAISS search, filters/enriches results by input scope and date range.
- `get_corpus_date_range()`: Returns earliest and latest conversation dates for a corpus.
- Input scope controls result enrichment: `search_only`, `top_100`, `top_100_with_context_1` (adds prev/next turns), `top_50_with_bio` (adds speaker bio and context window).

### `forage_search_tasks.py` — Search & Analysis Tasks

- `run_forage_search`: Celery task (interactive queue, 5 min timeout, 3 retries). Loads corpus data, checks permissions, runs queries across selected corpora, sorts by distance, formats results.
- `run_forage_analysis`: Celery task (interactive queue, 5 min timeout, 3 retries). Calls `run_rag_query()` with results and model, parses citations from markdown, reranks results by citation frequency.

### `forage_processing_tasks.py` — Corpus Processing Tasks

- `process_organization()`: Creates/updates corpus projects when an org is added.
- `sync_and_process_corpus()`: Orchestrates snippet sync + FAISS index build via Celery chord; sets/releases processing lock.
- `sync_conversation_snippets()`: Fetches speaker turns from Cortico API for one conversation; writes to database.
- `process_corpus()`: Calculates embeddings (`calculate_corpus_embeddings()`) and builds FAISS index (`build_faiss_index()`); marks corpus as not processing.
- `sync_public_conversations()`: Creates public corpus org/project if needed, syncs all public conversation IDs in parallel.
- `remove_organization()`: Deletes corpus projects for a removed organization.
- Most tasks run on the **background** queue (low priority).

## Key Data Structures

### Search Result

```python
{
  "res_idx": 1,
  "distance": 0.123,
  "corpus_type": "corpus_name",
  "conversation_id": 42,
  "conversation_title": "Community Discussion",
  "content": "Speaker turn text...",
  "speaker_name": "John Doe",
  "speaker_intro": "Bio from first turn",
  "prev_content": "...",
  "prev_speaker_name": "...",
  "next_content": "...",
  "next_speaker_name": "...",
  "audio_start_offset": 123.45,
  "playback_link": "https://...",
  "start_time": "HH:MM:SS"
}
```

### Corpus (API Response)

```json
{
  "name": "All Fora conversations",
  "description": "...",
  "conversationCount": 150,
  "earliestConversation": "2020-01-15",
  "latestConversation": "2024-03-01",
  "available": true
}
```

### Task Status (Poll Response)

```json
{
  "task_id": "abc123",
  "state": "SUCCESS",
  "status": "completed",
  "result": { ... }
}
```

## Search Technology

### FAISS

- Vector similarity search over pre-computed speaker turn embeddings.
- Serialized index stored in the database; loaded and cached in memory.
- Configurable `nprobe` for search accuracy/speed tradeoff.

### Embeddings

- Model: `all-MiniLM-L6-v2` (sentence-transformers)
- Cached encoder instance; optionally pre-warmed at startup via `PRELOAD_EMBEDDINGS=true`.

### RAG (Retrieval-Augmented Generation)

- Combines FAISS search results with OpenAI models (`gpt-4o`, `o1`, `o3`).
- Analysis includes citation markers; results are reranked by citation frequency.

## Database Schema

### Projects (Corpora)

- `id`, `name`, `description`
- `faiss_index`: Serialized FAISS index (binary blob)
- `processing`: Boolean flag indicating embeddings/index are being built
- `context_window`: Context window size

### Conversations

- `id`, `title`, `start_time`
- `project_id`: FK → Project

### Speaker Turns

- `id`, `conversation_id` (FK), `speaker_name`
- `words`, `word_timestamps`, `index_in_conversation`

## Error Handling

### Backend

- Consistent logging via `current_app.logger`.
- HTTP status codes: 200/202 on success, 400/401/403/404/429/500 on errors.
- Celery tasks retry up to 3 times on exception.

### Frontend

- `ApiError` class with status code, endpoint, and timestamp.
- User-friendly error messages via `handleApiError()`.
- Loading states and fallback UI for all async operations.

## Local Development

```bash
# Start all services
docker compose up --build

# Frontend (standalone dev server)
cd frontend && npm install && npm run dev
```
