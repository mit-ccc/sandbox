# Backend Tests

## Overview

Tests are organised by layer — models, services, and utilities — mirroring the
`app/` source tree. Every test file targets a single module and contains only
unit/integration tests that run entirely in-process (no network calls, no real
Celery workers).

## Structure

```
tests/
├── conftest.py                        # shared fixtures (app, db_session, models)
├── constants.py                       # shared test constants
├── blueprints/
│   └── test_forage_routes.py          # forage HTTP endpoints (search, export, task status, corpora, availability)
├── models/
│   ├── test_forage_query_model.py     # ForageQuery CRUD + relationships
│   ├── test_speaker_turn.py
│   └── … (other model tests)
├── services/
│   ├── test_cortico_sync.py           # conversation_needs_sync, get_cortico_resource_data_from_dict
│   └── test_forage_service.py        # forage search helpers (_get_target_num_results, _should_include_result, etc.)
└── utils/
    └── test_forage_utils.py           # forage utility functions (playback_link, fix_citations, format_results, etc.)
```

## Running the tests

From the `backend/` directory:

```bash
# Run all tests
pytest

# Run only Forage / Cortico tests
pytest tests/blueprints/test_forage_routes.py \
       tests/models/test_forage_query_model.py \
       tests/services/test_cortico_sync.py \
       tests/services/test_forage_service.py \
       tests/utils/test_forage_utils.py

# Run with verbose output
pytest -v

# Run a single test by name
pytest -k "test_local_is_outdated"
```

## Test philosophy

| Layer                 | Strategy                                                                                                                                               |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Blueprints**        | Use the `client` fixture to exercise HTTP routes end-to-end; Celery tasks are mocked so no workers are needed.                                         |
| **Models**            | Use the `db_session` fixture (transaction-rolled-back after each test) to exercise real SQLAlchemy ORM behaviour against an in-memory SQLite database. |
| **Service helpers**   | Pure-function tests using `MagicMock` where a database model is required as input. No Celery tasks are invoked.                                        |
| **Utility functions** | Pure-function tests — no fixtures required beyond `app` context for functions that call `current_app`.                                                 |

## Key fixtures (conftest.py)

| Fixture              | Scope    | Description                                                        |
| -------------------- | -------- | ------------------------------------------------------------------ |
| `mock_aws_secrets`   | session  | Auto-use; patches `get_aws_secret` to return test keys             |
| `app`                | session  | Flask application in testing mode                                  |
| `client`             | session  | Flask test client                                                  |
| `_db`                | session  | Creates/drops all tables once per session                          |
| `db_session`         | function | Wraps each test in a rolled-back transaction                       |
| `account`            | function | A persisted `Account` row                                          |
| `organization`       | function | A persisted `Organization` row                                     |
| `project`            | function | A persisted `Project` linked to `account` and `organization`       |
| `conversation`       | function | A persisted `Conversation` linked to `project`                     |
| `conversation_guide` | function | A persisted `ConversationGuide` linked to `account` and `project`  |
| `persona`            | function | A persisted `Persona` linked to `account`                          |
| `audio`              | function | A persisted `Media` row of type audio                              |
| `image`              | function | A persisted `Media` row of type image                              |
| `structural_tag`     | function | A persisted structural `Tag` linked to `account` and `project`     |
| `identity_tag`       | function | A persisted identity `Tag` linked to `account` and `project`       |
| `excerpt`            | function | A persisted `Excerpt` linked to `audio`, `conversation`, `persona` |
| `tool`               | function | A persisted `Tool` row                                             |

## Mocking strategy

Heavy dependencies are mocked at import time in `conftest.py`:

- **boto3 / botocore** – prevents AWS credential errors; `get_aws_secret` is
  patched to return a test Fernet key and a dummy OpenAI key.
- **torch / transformers / sentence_transformers** – prevents loading large ML
  models during test collection. Tests that exercise embedding-dependent code
  paths mock `get_encoder()` directly.
