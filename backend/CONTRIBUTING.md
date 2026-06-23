## Backend Contribution Guide

This document explains how to set up the **Flask backend**, how it is structured, and where to put new code so that someone unfamiliar with the codebase can jump in quickly.

---

## 1. Getting Set Up

Follow the set up steps in the root README.md.

---

## 2. High-Level Backend Architecture

Backend root: `backend/app/`

- **`__init__.py`**: defines `create_app`, wires config, extensions, blueprints, CLI, error handlers.
- **`celery.py`**: Celery application configuration.
- **`commands.py`**: custom Flask CLI commands (e.g., `init-db`, creating admins).
- **`config.py`**: configuration classes (`Config`, `TestConfig`) with DB, logging, security, mail, session.
- **`errors.py`**: custom error classes.
- **`admin/`**: Flask-Admin registration and admin UI setup.
- **`blueprints/`**: HTTP/API layer (Flask Blueprints).
- **`configurations/`**: static configuration files and data (e.g., forage config, corpus ID mappings).
- **`models/`**: SQLAlchemy models and ORM-related code.
- **`dbutils/`**: shared database operations / query helpers.
- **`services/`**: business logic, background tasks, cross-cutting services.
- **`templates/`**: Jinja templates (admin + security/login flows).
- **`utils/`**: external integrations, helpers, and shared utilities.

The main application factory is:

- `backend/app/__init__.py` → `create_app(testing: bool = False)`

It:

- Loads configuration (`Config` vs `TestConfig`).
- Configures logging.
- Initializes JWT (`JWTManager`).
- Initializes extensions: SQLAlchemy, Mail, Migrate, Flask-Security.
- Creates a shared Redis client and attaches `rate_limiter`, `openai_rate_limiter`, and `token_storage` to the app.
- Initializes Flask-Admin and Flask-Session.
- Registers blueprints (`auth`, `applications`, `forage` under `/api/`, and `frontend` at root).
- Registers root routes (`/` → redirect to `/dashboard`, `/health`).
- Registers a `SessionExpiredError` handler that logs the user out and cleans up tokens.
- Registers CLI commands (`init-db`, `create-admin`, `create-super-admin`, `add-super-admin-role`).
- Pre-warms the embedding model if `PRELOAD_EMBEDDINGS=true`.

---

## 3. Blueprints: HTTP & API Layer

Directory: `backend/app/blueprints/`

Submodules:

- **`applications/`** → application-related endpoints, mounted at `/api/applications`.
- **`auth/`** → authentication & session management, mounted at `/api/auth`.
- **`forage/`** → Forage-related endpoints (embedding/search/etc.), mounted at `/api/forage`.
- **`frontend/`** → routes that serve static/dashboards and handle frontend routing at root level.

Each subdir has:

- `__init__.py`: defines the blueprint object.
- `routes.py`: defines the HTTP routes for that domain.

**When adding or changing endpoints:**

- **Existing domain** (auth, forage, applications, conversation guides, frontend):
  - Add routes to the relevant `routes.py` file.
  - Follow existing patterns for:
    - Authentication/authorization decorators.
    - Request validation and error handling.
    - JSON response structure.

- **New domain** (new logical area of the API):
  - Create a new folder under `blueprints/` (e.g. `reports/`).
  - Add `__init__.py` that creates a `Blueprint`.
  - Add `routes.py` with the endpoints.
  - Expose the blueprint in `blueprints/__init__.py`.
  - Register it in `create_app` with a suitable `url_prefix`.

**Rule of thumb**

- Keep route functions thin: parse/validate the request, call **services** / **dbutils**, and return responses.

---

## 4. Models, DB Utilities, and Migrations

Directory: `backend/app/models/`

Key files:

- `__init__.py`: imports/exposes models and the `db` instance.
- `core.py`: base classes and shared model mixins (timestamps, IDs, etc.).
- Domain models:
  - `account.py`, `role.py`, `permission.py` (auth & permissions).
  - `organization.py`, `project.py`, `board.py` (org/project structure).
  - `conversation.py`, `speaker_turn.py`, `conversation_event.py`, `conversation_participant.py` (conversation data).
  - `conversation_guide.py`, `conversation_guide_section.py` (conversation guides).
  - `excerpt.py`, `medley.py`, `medley_excerpt.py`, `tag.py`, `excerpt_tag.py` (annotation & analysis).
  - `forage_query.py` (Forage search queries).
  - `tool.py`, `conversation_metric.py`, `persona.py`, `media.py`, `email_capture.py`, `conversion_voice.py`, etc.
  - `enums.py`: shared enum definitions.
- `association_tables.py`: many-to-many association tables.
- `check_constraints.py`: SQLAlchemy event listeners and DB constraints.
- `schemas.py`: schemas (if used) for serialization/validation.

**DB utilities** live in `backend/app/dbutils/`:

- `accounts.py`, `conversations.py`, `projects.py`, `roles.py`, etc.
- These implement reusable queries and DB operations that sit between models and business logic.

**When changing persistence:**

- **New field / relationship / table**:
  - Update or create an appropriate model in `models/`.
  - Add or update related queries in `dbutils/`.
  - Generate an Alembic migration:
    - `docker compose exec backend flask db migrate -m "add xyz to model abc"`
    - `docker compose exec backend flask db upgrade`

- **New reusable DB operation**:
  - Add a function to the relevant `dbutils/<domain>.py` file rather than repeating ad hoc query code in routes or services.

---

## 5. Services and Background Tasks

Directory: `backend/app/services/`

Services are aware of the Sandbox application and database and often make use of `dbutils`.

Typical contents:

- `authorization.py`: centralized authorization/permission checks.
- `common.py`: shared business logic services.
- `common_tasks.py`: shared Celery task services.
- `embeddings.py`: embedding model loading and encoding.
- `forage.py`: Forage domain logic.
- `forage_search_tasks.py`: Celery tasks for search operations.
- `forage_processing_tasks.py`: Celery tasks for embedding/processing.
- `cortico_sync.py`: Cortico data synchronization logic.
- `cortico_sync_tasks.py`: Celery tasks for Cortico sync orchestration.
- `nightly_sync_tasks.py`: Celery tasks for nightly scheduled sync operations.
- `tool_registry.py`: registry for available tools/integrations.

Celery configuration:

- `backend/app/celery.py`: defines the Celery app, configuration, and how tasks are discovered.

**When adding business logic:**

- Put **non-trivial** logic here instead of directly in `routes.py`.
- Patterns:
  - Route → call a function in `services/<domain>.py`.
  - That service function → use `dbutils` and `models` for persistence.

**When adding background work or async tasks:**

- Add a Celery task to:
  - An existing task module such as `cortico_sync_tasks.py` / `forage_tasks.py`, **or**
  - A new `<domain>_tasks.py` file if it’s a new domain or getting large.
- Ensure the module is imported/discoverable by Celery (follow existing patterns).
- Trigger the task from:
  - A route (HTTP-initiated job),
  - A CLI command (scheduled/one-off),
  - Another service layer function.

**Large modules**

- Some modules (like `cortico_sync_tasks.py`) can grow large.
- When they become unwieldy:
  - Split them into a directory with multiple files (e.g. `services/cortico_sync/__init__.py`, `core.py`, `tasks.py`), keeping public interfaces stable.

---

## 6. Utilities and Integrations

Directory: `backend/app/utils/`

Utilities do not know about the Sandbox and its applications. These are helper functions that interact with external APIs or run calculations.

Examples:

- `cortico/`: Cortico integration utilities (`api.py`, `token_storage.py`).
- `gpt.py`: GPT/LLM interaction logic.
- `forage.py`: embedding encoder helpers (`get_encoder()` etc.).
- `common.py`: shared small helpers.
- `rate_limiter.py`: rate limiter implementations (`CorticoRateLimiter`, `OpenAIRateLimiter`).

Static configuration and data that doesn't belong in the database lives in `backend/app/configurations/`:

- `configurations/forage/forage_config.py`: Forage-specific configuration.
- `configurations/forage/public_cortico_conversation_ids.py`: Cortico conversation ID mappings.
- `configurations/forage/narrative_analysis.txt`: static text resource for narrative analysis.

**Guidelines:**

- New external integrations (APIs, SDKs):
  - Create or extend a dedicated module in `utils/`.
  - Keep these modules focused on making network calls and handling low-level details.
- Cross-cutting helpers used by multiple blueprints/services:
  - Prefer adding to `utils/common.py` or a dedicated utility file over duplicating logic.

---

## 7. Admin, Security, and Templates

Admin:

- `backend/app/admin/__init__.py`: sets up Flask-Admin, model views, and admin-specific behavior.

Security & sessions:

- Configuration in `backend/app/config.py` (Flask-Security, session config).
- JWT & session handling in `backend/app/__init__.py`.
- Auth flows in `backend/app/blueprints/auth/routes.py`.

Templates:

- `backend/app/templates/admin/`: admin interface templates.
- `backend/app/templates/security/`: login, register, and related templates.

**When modifying login/admin behavior:**

- Update the relevant blueprint (`auth`) and the security config in `config.py`.
- Adjust templates under `templates/security/` or `templates/admin/` as needed.

---

## 8. Coding Conventions & Best Practices

**General**

- Follow existing style in the surrounding code.
- Use type hints where practical.
- Keep functions small and focused; push complex logic from routes into services.

**Where to put new code**

- **New endpoint for existing domain**:
  - Add route: `blueprints/<domain>/routes.py`.
  - Business logic: `services/<domain>.py`.
  - Data access: `dbutils/<domain>.py`.
  - Persistence changes: `models/<domain>.py` + migrations.

- **New domain / feature area**:
  - New blueprint under `blueprints/`.
  - New service module(s) under `services/`.
  - New models and dbutils modules if it introduces new tables or complex queries.

- **Shared helper used in multiple places**:
  - Add to `utils/` (or `services/common.py` if business-logic oriented).

**Error handling**

- Prefer consistent error responses from routes.
- Use existing exceptions (like `SessionExpiredError`) and patterns where available.
- Log at appropriate levels (INFO/WARNING/ERROR) using the app logger.

---

## 9. Testing and Local Development Tips

**Running tests**

```bash
cd backend
./run_tests.sh
```

or use the configured test tools (pytest, coverage) via `pyproject.toml`.

**Test configuration**

- The `TestConfig` in `backend/app/config.py` uses:
  - `TESTING = True`
  - An in-memory SQLite DB
  - CSRF disabled for easier testing

**Good patterns for tests**

- Use the Flask test client with `create_app(testing=True)`.
- Use factory functions/fixtures for creating model instances.
- Test at the **service** or **route** level when possible, not just individual helpers.

---

## 10. Summary: Quick “Where Do I Put X?” Cheatsheet

- **New API route** for auth/forage/applications/conversation guides:
  - `blueprints/<domain>/routes.py`
- **New API domain**:
  - New folder under `blueprints/` + registration in `blueprints/__init__.py` and `create_app`.
- **Complex business logic**:
  - `services/<domain>.py`
- **Common DB queries / updates**:
  - `dbutils/<domain>.py`
- **New models / fields / relationships**:
  - `models/<domain>.py` + Alembic migration.
- **Background job / scheduled task**:
  - `services/<domain>_tasks.py` (or a dedicated tasks module) + Celery integration.
- **External API, rate limiting, LLM helpers, misc utilities**:
  - `utils/*.py`

If you’re unsure where something should live, default to following the pattern of the closest existing feature (route → service → dbutils → models), and keep route functions as thin as possible.
