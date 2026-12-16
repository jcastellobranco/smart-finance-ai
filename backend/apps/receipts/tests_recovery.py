from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from apps.households.tests import make_household

from .models import ReceiptUpload
from .tasks import sweep_receipt_jobs

User = get_user_model()


class ReceiptRecoverySweepTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("receipt-worker", password="pass12345")
        self.household = make_household(self.user)

    def create_receipt(self, **kwargs):
        return ReceiptUpload.objects.create(
            household=self.household,
            uploaded_by=self.user,
            file=SimpleUploadedFile("receipt.pdf", b"%PDF-1.4"),
            **kwargs,
        )

    @mock.patch("apps.receipts.tasks.process_receipt_task.delay")
    def test_sweep_requeues_old_pending_receipts(self, delay):
        receipt = self.create_receipt()
        ReceiptUpload.objects.filter(pk=receipt.pk).update(
            created_at=timezone.now() - timedelta(minutes=2)
        )

        result = sweep_receipt_jobs.run()

        self.assertEqual(result, {"dispatched": 1})
        delay.assert_called_once_with(receipt.pk)
        receipt.refresh_from_db()
        self.assertIsNotNone(receipt.last_queued_at)
        self.assertEqual(receipt.status, ReceiptUpload.Status.PENDING)

    @mock.patch("apps.receipts.tasks.process_receipt_task.delay")
    def test_sweep_recovers_receipt_abandoned_by_dead_worker(self, delay):
        receipt = self.create_receipt(status=ReceiptUpload.Status.PROCESSING)
        ReceiptUpload.objects.filter(pk=receipt.pk).update(
            created_at=timezone.now() - timedelta(minutes=25),
            processing_started_at=timezone.now() - timedelta(minutes=25),
        )

        result = sweep_receipt_jobs.run()

        self.assertEqual(result, {"dispatched": 1})
        delay.assert_called_once_with(receipt.pk)
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, ReceiptUpload.Status.PENDING)
        self.assertIsNone(receipt.processing_started_at)
        self.assertIsNotNone(receipt.last_queued_at)

    @mock.patch(
        "apps.receipts.tasks.process_receipt_task.delay",
        side_effect=ConnectionError("Redis unavailable"),
    )
    def test_sweep_keeps_receipt_retryable_when_broker_is_down(self, delay):
        receipt = self.create_receipt()
        ReceiptUpload.objects.filter(pk=receipt.pk).update(
            created_at=timezone.now() - timedelta(minutes=2)
        )

        result = sweep_receipt_jobs.run()

        self.assertEqual(result, {"dispatched": 0})
        delay.assert_called_once_with(receipt.pk)
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, ReceiptUpload.Status.PENDING)
        self.assertIsNone(receipt.last_queued_at)

    @mock.patch("apps.receipts.tasks.process_receipt_task.delay")
    def test_sweep_does_not_requeue_recent_or_terminal_receipts(self, delay):
        recent = self.create_receipt()
        completed = self.create_receipt(status=ReceiptUpload.Status.COMPLETED)
        failed = self.create_receipt(status=ReceiptUpload.Status.FAILED)
        old = timezone.now() - timedelta(minutes=30)
        ReceiptUpload.objects.filter(pk__in=[recent.pk, completed.pk, failed.pk]).update(
            created_at=old
        )

        result = sweep_receipt_jobs.run()

        self.assertEqual(result, {"dispatched": 0})
        delay.assert_not_called()

    @mock.patch("apps.receipts.tasks.process_receipt_task.delay")
    def test_sweep_does_not_requeue_recently_dispatched_pending_receipt(self, delay):
        receipt = self.create_receipt(
            last_queued_at=timezone.now() - timedelta(minutes=2)
        )
        ReceiptUpload.objects.filter(pk=receipt.pk).update(
            created_at=timezone.now() - timedelta(minutes=30)
        )

        result = sweep_receipt_jobs.run()

        self.assertEqual(result, {"dispatched": 0})
        delay.assert_not_called()
