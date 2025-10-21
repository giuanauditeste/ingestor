from celery import Celery
from app.core.config import settings

celery_app = Celery('preprocess_tasks',
                    broker=settings.CELERY_BROKER_URL,
                    backend=settings.CELERY_RESULT_BACKEND,
                    include=['app.workers.tasks'])

celery_app.conf.update(
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    timezone='UTC',
    enable_utc=True,
    task_default_queue=settings.RABBITMQ_PREPROCESS_TRIGGER_QUEUE,
    task_default_exchange=settings.RABBITMQ_PREPROCESS_TRIGGER_QUEUE,
    task_default_routing_key=settings.RABBITMQ_PREPROCESS_TRIGGER_QUEUE
)
