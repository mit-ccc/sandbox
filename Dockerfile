# --- STAGE: Frontend ---

    FROM node:20-slim AS frontend-builder
    WORKDIR /frontend
    
    # Copy and install packages first
    COPY frontend/package.json frontend/package-lock.json .
    COPY frontend/forage/package.json ./forage/
    COPY frontend/shell/package.json ./shell/
    COPY frontend/shared/package.json ./shared/
    RUN npm install
    
    # Build frontend
    COPY frontend/ .
    RUN cd forage && npm run build && cd ../shell && npm run build
    
    
    # --- STAGE: Backend ---
    
    FROM python:3.13-slim AS sandbox-base
    WORKDIR /sandbox
    
    # Install system dependencies
    RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc g++ libpq-dev libblas-dev liblapack-dev gfortran python3-dev \
        && rm -rf /var/lib/apt/lists/*
    
    # Pip install block with a shared cache mount
    COPY backend/pyproject.toml .
    RUN --mount=type=cache,target=/root/.cache \
        pip install --upgrade pip setuptools wheel && \
        pip install numpy pandas faiss-cpu sentence-transformers && \
        pip install -e .
    
    # Then copy backend code
    COPY backend/ .
    
    
    # -- STAGE: Lightweight Base for CI ---
    # Only installs system deps and pyproject.toml so pip layers are cached
    # independently of source code changes.

    FROM python:3.13-slim AS ci-base

    # Install build tools for psycopg2
    RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc libpq-dev libc6-dev \
        && rm -rf /var/lib/apt/lists/*

    # Copy only pyproject.toml so dep installs are cached unless deps change
    COPY backend/pyproject.toml .
    RUN pip install --no-cache-dir "setuptools>=68.0.0"


    # --- STAGE: Test ---

    FROM ci-base AS test

    # Install test deps BEFORE copying source — cached unless pyproject.toml changes
    RUN pip install --no-cache-dir .[test]

    # Copy source after pip install so .py changes don't bust the dep cache
    COPY backend/ ./backend
    COPY frontend/ ./frontend

    WORKDIR /backend
    CMD ["pytest", "--maxfail=1", "--disable-warnings", "-q"]


    # --- STAGE: Lint ---

    FROM ci-base AS lint

    # Install additional system deps and lint extras before copying source
    RUN apt-get update && apt-get install -y --no-install-recommends \
        nodejs npm jq && rm -rf /var/lib/apt/lists/*
    RUN pip install --no-cache-dir .[lint] && \
        npm install -g prettier eslint

    # Copy source after pip install so .py changes don't bust the dep cache
    COPY backend/ ./backend
    COPY frontend/ ./frontend

    COPY scripts/run-eslint.sh /scripts/run-eslint.sh
    RUN chmod +x /scripts/run-eslint.sh

    # Frontend linting
    WORKDIR /frontend
    RUN npx prettier --check . && cd ../scripts && ./run-eslint.sh

    # Backend linting
    WORKDIR /backend
    RUN ruff check . && mypy . --install-types --non-interactive --ignore-missing-imports
    
    
    # --- STAGE: Dev ---
    
    FROM sandbox-base AS sandbox-dev
    ENV FLASK_ENV=development
    ENV FLASK_DEBUG=1
    
    # Copy built frontend assets outside /sandbox so bind mounts don't shadow them
    COPY --from=frontend-builder /frontend/shell/dist /static/shell/
    COPY --from=frontend-builder /frontend/forage/dist /static/forage/

    CMD ["flask", "run", "--host=0.0.0.0", "--debug"]


    # --- STAGE: Prod ---

    FROM sandbox-base AS sandbox-prod
    ENV FLASK_ENV=production

    # Copy built frontend assets outside /sandbox so bind mounts don't shadow them
    COPY --from=frontend-builder /frontend/shell/dist /static/shell/
    COPY --from=frontend-builder /frontend/forage/dist /static/forage/
    
    # Create a non-root user to run the application
    RUN useradd -m appuser
    USER appuser
    
    # Run with Gunicorn
    CMD ["gunicorn", "--bind", "0.0.0.0:5000","--workers", "2", "--timeout", "120", "--graceful-timeout", "120", "app:create_app()"]