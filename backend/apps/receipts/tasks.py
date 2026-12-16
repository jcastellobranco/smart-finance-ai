"""Background OCR; extraction never creates an unreviewed expense."""
import logging
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .extraction import extract_receipt
from .models import ReceiptUpload

logger = logging.getLogger(__name__)

PENDING_REQUEUE_AFTER = timedelta(minutes=5)
PROCESSING_STALE_AFTER = timedelta(minutes=20)
PENDING_MIN_AGE = timedelta(minutes=1)
SWEEPER_BATCH_SIZE = 100


@shared_task(bind=True, max_retries=3)
def process_receipt_task(self, receipt_id: int):
    with transaction.atomic():
        receipt = ReceiptUpload.objects.select_for_update().get(pk=receipt_id)
        if receipt.status in {ReceiptUpload.Status.COMPLETED, ReceiptUpload.Status.REVIEW}:
            return
        # A duplicate delivery must not run OCR concurrently. A lost worker is
        # recovered by sweep_receipt_jobs after the processing lease expires.
        if receipt.status == ReceiptUpload.Status.PROCESSING:
            return
        receipt.status = ReceiptUpload.Status.PROCESSING
        receipt.processing_started_at = timezone.now()
        receipt.error_message = ""
        receipt.save(update_fields=[
            "status", "processing_started_at", "error_message"
        ])

    try:
        receipt = ReceiptUpload.objects.get(pk=receipt_id)
        result = extract_receipt(receipt.file.path)
        with transaction.atomic():
            receipt = ReceiptUpload.objects.select_for_update().get(pk=receipt_id)
            if receipt.status in {ReceiptUpload.Status.COMPLETED, ReceiptUpload.Status.REVIEW}:
                return
            receipt.raw_text = result.raw_text
            receipt.extracted_data = result.fields
            receipt.status = ReceiptUpload.Status.REVIEW
            receipt.processed_at = timezone.now()
            receipt.processing_started_at = None
            receipt.save(update_fields=[
                "raw_text", "extracted_data", "status", "processed_at",
                "processing_started_at",
            ])
    except Exception as exc:
        logger.exception("Receipt extraction failed for receipt_id=%s", receipt_id)
        with transaction.atomic():
            receipt = ReceiptUpload.objects.select_for_update().get(pk=receipt_id)
            if self.request.retries < self.max_retries:
                receipt.status = ReceiptUpload.Status.PENDING
                receipt.processing_started_at = None
                receipt.last_queued_at = timezone.now()
                receipt.error_message = "Receipt processing will be retried."
                receipt.save(update_fields=[
                    "status", "processing_started_at", "last_queued_at",
                    "error_message",
                ])
                retry_countdown = min(60 * (2 ** self.request.retries), 300)
            else:
                receipt.status = ReceiptUpload.Status.FAILED
                receipt.processing_started_at = None
                receipt.error_message = "Receipt extraction failed; try a clearer image."
                receipt.save(update_fields=[
                    "status", "processing_started_at", "error_message"
                ])
                retry_countdown = None

        if retry_countdown is not None:
            raise self.retry(exc=exc, countdown=retry_countdown)
        raise


@shared_task
def sweep_receipt_jobs():
    """Re-dispatch old pending receipts and recover tasks abandoned by dead workers."""
    now = timezone.now()
    stale_processing = ReceiptUpload.objects.filter(
        status=ReceiptUpload.Status.PROCESSING,
    ).filter(
        Q(processing_started_at__lte=now - PROCESSING_STALE_AFTER)
        | Q(
            processing_started_at__isnull=True,
            created_at__lte=now - PROCESSING_STALE_AFTER,
        )
    )
    stale_processing.update(
        status=ReceiptUpload.Status.PENDING,
        processing_started_at=None,
        last_queued_at=None,
        error_message="Previous worker stopped before finishing; retrying.",
    )

    candidates = ReceiptUpload.objects.filter(
        status=ReceiptUpload.Status.PENDING,
        created_at__lte=now - PENDING_MIN_AGE,
    ).filter(
        Q(last_queued_at__isnull=True)
        | Q(last_queued_at__lte=now - PENDING_REQUEUE_AFTER)
    ).order_by("created_at").values_list("pk", flat=True)[:SWEEPER_BATCH_SIZE]

    dispatched = 0
    for receipt_id in candidates:
        claimed_at = timezone.now()
        claimed = ReceiptUpload.objects.filter(
            pk=receipt_id,
            status=ReceiptUpload.Status.PENDING,
        ).filter(
            Q(last_queued_at__isnull=True)
            | Q(last_queued_at__lte=claimed_at - PENDING_REQUEUE_AFTER)
        ).update(last_queued_at=claimed_at)
        if not claimed:
            continue

        try:
            process_receipt_task.delay(receipt_id)
            dispatched += 1
        except Exception:
            logger.exception(
                "Receipt sweeper could not enqueue receipt_id=%s", receipt_id
            )
            ReceiptUpload.objects.filter(
                pk=receipt_id,
                status=ReceiptUpload.Status.PENDING,
                last_queued_at=claimed_at,
            ).update(last_queued_at=None)

    return {"dispatched": dispatched}
