"""Application initialization."""

import logging
import os
import time
from typing import Any

import faiss
import redis
from flask import Flask, current_app, redirect
from flask_cors import CORS
from flask_jwt_extended import JWTManager, get_jwt_identity, verify_jwt_in_request
from flask_mail import Mail
from flask_migrate import Migrate
from flask_security import Security, SQLAlchemyUserDatastore
from flask_session import Session
from werkzeug.wrappers import Response

from .models import Account, Role, db
from .utils.cortico import CorticoTokenStorage
from .utils.rate_limiter import CorticoRateLimiter, OpenAIRateLimiter

faiss.omp_set_num_threads(4)


def create_app(config_override: dict[str, Any] | None = None) -> Flask:
    start = time.time()
    app = Flask(__name__, static_folder="/static")

    # --- Load configuration ---
    app.config.from_object("app.config.Config")
    if config_override:
        app.config.update(config_override)

    # --- Configure logging ---
    log_level = getattr(logging, app.config.get("LOG_LEVEL", "INFO"))
    logging.basicConfig(
        level=log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    app.logger.setLevel(log_level)

    # --- Configure JWT ---
    JWTManager(app)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY must be set")
    app.config["JWT_SECRET_KEY"] = app.config["SECRET_KEY"]

    # --- Configure CORS ---
    allowed_origins = app.config["CORS_ORIGINS"]
    CORS(app, origins=allowed_origins, allow_headers=["Content-Type", "Authorization"])

    # --- Initialize extensions ---
    db.init_app(app)
    Mail(app)
    Migrate(app, db)

    # Import checks to register SQLAlchemy event listeners
    from .models import check_constraints  # noqa: F401

    # --- Redis-based services ---
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    app.config["REDIS_URL"] = redis_url

    # Create shared Redis client with basic settings
    redis_client = redis.Redis.from_url(
        redis_url,
        decode_responses=False,
    )
    app.redis = redis_client

    rate_limiter = CorticoRateLimiter(redis_client=redis_client, logger=app.logger)
    app.rate_limiter = rate_limiter

    openai_rate_limiter = OpenAIRateLimiter(
        redis_client=redis_client, logger=app.logger
    )
    app.openai_rate_limiter = openai_rate_limiter

    token_storage = CorticoTokenStorage(redis_client=redis_client, logger=app.logger)
    app.token_storage = token_storage

    # --- Initialize Flask-Security ---
    user_datastore = SQLAlchemyUserDatastore(db, Account, Role)
    Security(app, user_datastore)

    # Store user_datastore in app context for CLI commands
    app.user_datastore = user_datastore

    # --- Initialize Flask-Admin ---
    # Import admin after everything is configured to avoid import issues
    from .admin import init_admin

    admin = init_admin(app)  # noqa: F841

    # --- Configure Flask-Session ---
    Session(app)

    # --- Configure blueprints ---
    from .blueprints import applications_bp, auth_bp, forage_bp, frontend_bp

    # Register API routes with /api prefix
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(applications_bp, url_prefix="/api/applications")
    app.register_blueprint(forage_bp, url_prefix="/api/forage")

    # Register frontend routes at root level
    app.register_blueprint(frontend_bp)

    # --- Configure root routes ---
    @app.route("/")
    def index() -> Response:
        return redirect("/dashboard")

    @app.route("/health")
    def health() -> tuple[str, int]:
        return "ok", 200

    # --- Configure error handlers ---
    from .blueprints.auth.routes import cortico_logout
    from .errors import SessionExpiredError

    @app.errorhandler(SessionExpiredError)
    def handle_session_expired_error(
        error: SessionExpiredError,
    ) -> tuple[Response, int]:
        """Log a user out when their session expires and return a 401 error."""
        # Clean up stored tokens for the user
        try:
            verify_jwt_in_request(optional=True)
            user_id = get_jwt_identity()
            if user_id:
                current_app.logger.info(
                    f"Cleaning up tokens for user {user_id} due to session expiration"
                )
                current_app.token_storage.delete_tokens(user_id)
        except Exception as e:
            current_app.logger.warning(f"Could not clean up tokens: {e}")

        return cortico_logout()

    from .commands import (
        add_super_admin_role,
        create_admin,
        create_super_admin,
        init_db,
        resync_all_corpora,
        resync_org_corpora,
    )

    app.cli.add_command(create_super_admin)
    app.cli.add_command(create_admin)
    app.cli.add_command(init_db)
    app.cli.add_command(add_super_admin_role)
    app.cli.add_command(resync_all_corpora)
    app.cli.add_command(resync_org_corpora)

    # Pre-warm the embedding model to avoid first-request timeout
    if not app.config.get("TESTING", False) and app.config.get(
        "PRELOAD_EMBEDDINGS", False
    ):
        from .utils.forage import get_encoder

        app.logger.info("Pre-loading embedding model...")
        try:
            encoder = get_encoder()
            # Do a test encode to fully initialize
            encoder(["test"])
            app.logger.info("Embedding model loaded successfully")
        except Exception as e:
            app.logger.warning(f"Could not pre-load embedding model: {e}")

        end = time.time()
        app.logger.info(f"App initialized in {end - start} seconds")

    return app
