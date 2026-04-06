from celery import Celery
from app.core.config.settings import settings

celery_app = Celery(
    "financial_intelligence_lab",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.sentiment",
        "app.tasks.prediction",
        "app.tasks.vision",
        "app.tasks.rebalancing",
        "app.tasks.ingestion",
    ],
)

celery_app.conf.update(
    broker_connection_retry_on_startup=True,
    # serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",

    # behavior
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,

    # timeouts
    task_soft_time_limit=300,
    task_time_limit=600,

    # queues
    task_routes={
        "app.tasks.sentiment.*": {"queue": "ml"},
        "app.tasks.prediction.*": {"queue": "ml"},
        "app.tasks.vision.*": {"queue": "ml"},
        "app.tasks.rebalancing.*": {"queue": "default"},
        "app.tasks.ingestion.*": {"queue": "ingestion"},
    },
)
