import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("smart_finance_ai")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=840,
    task_time_limit=900,
    beat_schedule={
        "sweep-receipt-jobs-every-minute": {
            "task": "apps.receipts.tasks.sweep_receipt_jobs",
            "schedule": crontab(minute="*"),
        },
    },
)
app.autodiscover_tasks()
