from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase

from apps.households.tests import make_household

from .models import ReceiptUpload

User = get_user_model()

VALID_PDF = b"%PDF-1.4\nTOTAL 10.00\n"


@mock.patch("apps.receipts.application.process_receipt_task.delay")
class ReceiptHouseholdMembershipTests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", password="pass12345")
        self.bob = User.objects.create_user("bob", password="pass12345")
        self.alice_home = make_household(self.alice, "Alice home")
        self.bob_home = make_household(self.bob, "Bob home")
        self.client.force_authenticate(self.alice)

    def upload(self, household):
        # Processing is queued on commit, so run those callbacks here.
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                "/api/receipts/",
                {
                    "household": household.id,
                    "file": SimpleUploadedFile(
                        "receipt.pdf", VALID_PDF, content_type="application/pdf"
                    ),
                },
                format="multipart",
            )

    def test_member_can_upload_receipt_to_own_household(self, delay):
        response = self.upload(self.alice_home)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        delay.assert_called_once()

    def test_broker_failure_does_not_fail_upload_or_lose_receipt(self, delay):
        delay.side_effect = ConnectionError("Redis unavailable")

        response = self.upload(self.alice_home)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        receipt = ReceiptUpload.objects.get(household=self.alice_home)
        self.assertEqual(receipt.status, ReceiptUpload.Status.PENDING)
        self.assertIsNone(receipt.last_queued_at)
        delay.assert_called_once()

    def test_cannot_upload_receipt_to_household_user_is_not_member_of(self, delay):
        response = self.upload(self.bob_home)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("household", response.data)
        self.assertFalse(ReceiptUpload.objects.filter(household=self.bob_home).exists())
        delay.assert_not_called()

    def test_receipt_cannot_be_updated_so_it_cannot_change_household(self, delay):
        receipt = ReceiptUpload.objects.create(
            household=self.alice_home,
            uploaded_by=self.alice,
            file=SimpleUploadedFile("r.txt", b"x"),
        )
        response = self.client.patch(
            f"/api/receipts/{receipt.id}/",
            {"household": self.bob_home.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        receipt.refresh_from_db()
        self.assertEqual(receipt.household, self.alice_home)


class ReceiptFileDownloadTests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", password="pass12345")
        self.bob = User.objects.create_user("bob", password="pass12345")
        self.alice_home = make_household(self.alice, "Alice home")
        self.receipt = ReceiptUpload.objects.create(
            household=self.alice_home,
            uploaded_by=self.alice,
            file=SimpleUploadedFile("r.txt", b"TOTAL 42.00"),
        )
        self.url = f"/api/receipts/{self.receipt.id}/file/"

    def test_member_can_download_receipt_file(self):
        self.client.force_authenticate(self.alice)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(b"".join(response.streaming_content), b"TOTAL 42.00")
        self.assertIn("attachment", response["Content-Disposition"])

    def test_download_sends_nosniff_header(self):
        self.client.force_authenticate(self.alice)
        response = self.client.get(self.url)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")

    def test_missing_file_on_disk_returns_404(self):
        self.receipt.file.storage.delete(self.receipt.file.name)
        self.client.force_authenticate(self.alice)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_non_member_cannot_download_receipt_file(self):
        self.client.force_authenticate(self.bob)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_anonymous_cannot_download_receipt_file(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_api_does_not_expose_public_media_url(self):
        self.client.force_authenticate(self.alice)
        response = self.client.get(f"/api/receipts/{self.receipt.id}/")
        self.assertNotIn("file", response.data)
        self.assertTrue(response.data["file_url"].endswith(self.url))
