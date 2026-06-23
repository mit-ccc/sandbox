# CCC Sandbox

> **Archived.** This repository is no longer actively maintained. It is preserved here as a reference for the prototypes built during the project.

The CCC Sandbox was a prototyping environment for tools that use [Cortico](https://cortico.ai) conversation data. It connects to the Cortico API using Cortico authentication, so running the applications requires a valid Cortico account and API access.

The sandbox is a modular monorepo combining a Flask backend with React micro-frontend applications. Prototypes built here include:

- **Forage** — a tool for exploring and analyzing Cortico conversation data
- **Shell** — a host application for loading and composing micro-frontends

## Architecture

**Backend** (`backend/`):

- Flask with Blueprints for modular routing
- SQLAlchemy models with Alembic migrations
- Celery for async task processing (interactive and background queues)
- PostgreSQL for persistence, Redis as the Celery broker
- Flask-Admin for internal data management

**Frontend** (`frontend/`):

- React micro-frontends built with Vite
- npm workspaces with a shared component library (`frontend/shared/`)
- Applications: `forage/`, `shell/`

## Data Access

This project queries the Cortico API directly. Without Cortico authentication credentials, the applications will not have access to any conversation data. Contact [Cortico](https://cortico.ai) for API access.

## Local Development

### Prerequisites

- Docker and Docker Compose
- Node.js 20+
- Python 3.11.9 (recommend [`pyenv`](https://github.com/pyenv/pyenv))

### Python Setup

```bash
# Using pyenv (recommended)
pyenv install 3.11.9
pyenv virtualenv 3.11.9 sandbox-venv
pyenv activate sandbox-venv

# Or using venv
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
make install-dev
```

This installs Python dependencies from `pyproject.toml`, configures pre-commit hooks, and installs frontend packages.

### Backend

Start all backend services (Flask, PostgreSQL, Redis, Celery):

```bash
docker compose up --build
```

Initialize the database on first run:

```bash
make setup-db
# or manually:
docker compose exec backend flask init-db
```

Create a local admin user:

```bash
docker compose exec backend flask create-super-admin admin@example.com 1234
```

The admin interface is available at [http://localhost:5001/admin/](http://localhost:5001/admin/).

### Frontend

```bash
cd frontend
npm install
npm run start
```

The console will print the URLs for each running application.

### Database Migrations

After modifying SQLAlchemy models:

```bash
docker compose exec backend flask db migrate -m "description"
docker compose exec backend flask db upgrade
```

## License

See [LICENSE](LICENSE).
