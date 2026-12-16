"""Receipt application orchestration, independent from HTTP views."""
import logging

from django.db import transaction
from django.utils import timezone

from .models import ReceiptUpload
from .tasks import process_receipt_task

logger = logging.getLogger(__name__)


def _enqueue_receipt(receipt_id: int) -> None:
    """Best-effort initial dispatch; the periodic sweeper is the recovery path."""
    try:
        process_receipt_task.delay(receipt_id)
    except Exception:
        logger.exception(
            "Could not enqueue OCR for receipt_id=%s; the receipt sweeper will retry",
            receipt_id,
        )
        return

    ReceiptUpload.objects.filter(
        pk=receipt_id,
        status=ReceiptUpload.Status.PENDING,
    ).update(last_queued_at=timezone.now())


def create_receipt(*, serializer, user):
    with transaction.atomic():
        receipt = serializer.save(uploaded_by=user)
        transaction.on_commit(
            lambda receipt_id=receipt.pk: _enqueue_receipt(receipt_id)
        )
    return receipt
