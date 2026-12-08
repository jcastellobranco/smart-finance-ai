from pathlib import Path

from django.db import transaction
from django.http import FileResponse, Http404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request

from .models import ReceiptUpload
from .serializers import ReceiptUploadSerializer
from .tasks import process_receipt_task


class ReceiptUploadViewSet(viewsets.ModelViewSet):
    serializer_class = ReceiptUploadSerializer
    parser_classes = [MultiPartParser, FormParser]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return (
            ReceiptUpload.objects.filter(household__members__user=self.request.user)
            .select_related("household", "uploaded_by")
            .distinct()
        )

    def perform_create(self, serializer):
        with transaction.atomic():
            receipt = serializer.save(uploaded_by=self.request.user)
            transaction.on_commit(lambda: process_receipt_task.delay(receipt.pk))

    @action(detail=True, methods=["get"])
    def file(self, request: Request, pk: str | None = None) -> FileResponse:
        """Download the receipt file; only members of its household get here."""
        receipt = self.get_object()
        try:
            handle = receipt.file.open("rb")
        except (FileNotFoundError, ValueError) as exc:
            raise Http404("Receipt file not found.") from exc
        return FileResponse(
            handle,
            as_attachment=True,
            filename=Path(receipt.file.name).name,
        )
