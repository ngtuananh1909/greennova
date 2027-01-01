"""Celery 5.6 application configuration, queues, and Beat schedule."""

from celery import Celery
from celery.schedules import crontab
from kombu import Queue

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "greennova",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks.post_meeting",
        "app.workers.tasks.retention",
        "app.workers.tasks.escalation",
        "app.workers.tasks.summary",
    ],
)

celery_app.conf.update(
    task_default_queue="backend",
    task_queues=(
        Queue("backend"),
        Queue("post_meeting"),
        Queue("retention"),
        Queue("summary"),
    ),
    task_routes={
        "app.workers.tasks.post_meeting.*": {"queue": "post_meeting"},
        "app.workers.tasks.escalation.*": {"queue": "post_meeting"},
        "app.workers.tasks.retention.*": {"queue": "retention"},
        "app.workers.tasks.summary.*": {"queue": "summary"},
    },
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "hopro-hourly-audio-retention-purge": {
            "task": "app.workers.tasks.retention.purge_expired_audio",
            "schedule": crontab(minute=0),  # Every hour
            "options": {"queue": "retention"},
        },
        "hopro-pending-word-escalation-15m": {
            "task": "app.workers.tasks.escalation.escalate_expired_pending_words",
            "schedule": crontab(minute="*/15"),  # Every 15 minutes
            "options": {"queue": "post_meeting"},
        },
    },
)
