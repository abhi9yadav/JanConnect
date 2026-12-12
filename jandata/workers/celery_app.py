from celery import Celery

from backend.app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "jandata",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["jandata.scheduler.tasks"],
)

celery_app.conf.update(
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
)

from jandata.scheduler.tasks import DEFAULT_BEAT_SCHEDULE  # noqa: E402

celery_app.conf.beat_schedule = DEFAULT_BEAT_SCHEDULE
