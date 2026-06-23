"""Celery configuration for the application."""

import os
from typing import Any

from celery import Celery, Task
from celery.schedules import crontab
from celery.signals import worker_process_init
from flask import Flask

from app.utils.forage import get_encoder

redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")


celery_app = Celery("ccc-sandbox", broker=redis_url, backend=redis_url)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_track_started=True,
    task_reject_on_worker_lost=True,
    task_time_limit=3600,
    task_soft_time_limit=3300,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=500,
    broker_connection_retry_on_startup=True,
    result_expires=3600,  # Results expire after 1 hour
    beat_schedule_filename="/tmp/celerybeat-schedule",
    task_default_queue="interactive",
    task_routes={
        "app.services.forage_search_tasks.*": {"queue": "interactive"},
        "app.services.forage_processing_tasks.*": {"queue": "background"},
        "app.services.cortico_sync_tasks.*": {"queue": "background"},
        "app.services.nightly_sync_tasks.*": {"queue": "background"},
        "app.services.common_tasks.*": {"queue": "background"},
    },
)

# Sync schedule
celery_app.conf.beat_schedule = {
    "nightly-cortico-sync": {
        "task": "app.services.nightly_sync_tasks.nightly_cortico_sync",
        "schedule": crontab(hour=6, minute=0),  # 6 AM UTC daily (2 AM EDT)
    },
}


# Lazy Flask app creation - only happens in Celery workers
_flask_app = None


def get_flask_app() -> Flask:
    """Get or create Flask app instance for Celery tasks."""
    global _flask_app
    if _flask_app is None:
        from app import create_app

        _flask_app = create_app()
    return _flask_app


# Make tasks run within Flask app context
class ContextTask(Task):
    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        app = get_flask_app()  # Create app lazily
        with app.app_context():
            return self.run(*args, **kwargs)


# Set context first
celery_app.Task = ContextTask


@worker_process_init.connect  # type: ignore[untyped-decorator]
def warm_worker(**kwargs: Any) -> None:
    """Pre-load the Flask app and embedding model in each worker process on startup."""
    app = get_flask_app()
    with app.app_context():
        if app.config.get("PRELOAD_EMBEDDINGS", False):
            try:
                encoder = get_encoder()
                encoder(["warmup"])
                app.logger.info("Worker embedding model pre-loaded")
            except Exception as e:
                app.logger.warning(f"Worker model pre-load failed: {e}")


# Import tasks to register them
from app.services import (  # noqa: F401, E402
    common_tasks,
    cortico_sync_tasks,
    forage_processing_tasks,
    forage_search_tasks,
    nightly_sync_tasks,
)
