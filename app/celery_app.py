import os

from celery import Celery

from app.storage import RETENTION_SECONDS

BROKER_URL = os.getenv("CELERY_BROKER_URL", os.getenv("REDIS_URL", "redis://localhost:6379/0"))
RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", BROKER_URL)
EAGER = os.getenv("CELERY_TASK_ALWAYS_EAGER", "false").lower() == "true"

celery = Celery("jobs", broker=BROKER_URL, backend=RESULT_BACKEND, include=["app.tasks"])
celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,  # a crashed worker does not lose the job
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,  # long jobs: do not hoard messages
    task_time_limit=300,
    task_soft_time_limit=240,
    task_track_started=True,
    worker_send_task_events=True,  # what the monitoring listens to
    task_send_sent_event=True,
    result_expires=RETENTION_SECONDS,  # state and file disappear together
    task_always_eager=EAGER,
    task_eager_propagates=False,
    task_store_eager_result=True,
    beat_schedule={
        "cleanup-old-reports": {
            "task": "app.tasks.cleanup_old_reports",
            "schedule": float(os.getenv("CLEANUP_INTERVAL_SECONDS", "600")),
        },
    },
)
