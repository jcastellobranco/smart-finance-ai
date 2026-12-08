from django.urls import reverse
from rest_framework import serializers

from apps.households.access import HouseholdImmutableOnUpdateMixin, MemberHouseholdField

from .models import ReceiptUpload


class ReceiptUploadSerializer(
    HouseholdImmutableOnUpdateMixin, serializers.ModelSerializer
):
    household = MemberHouseholdField()
    # Uploads are write-only: files are downloaded through the authenticated
    # /api/receipts/<id>/file/ endpoint, never from a public /media/ URL.
    file = serializers.FileField(write_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = ReceiptUpload
        fields = [
            "id",
            "household",
            "uploaded_by",
            "file",
            "file_url",
            "status",
            "raw_text",
            "extracted_data",
            "error_message",
            "created_at",
            "processed_at",
        ]
        read_only_fields = [
            "file_url",
            "uploaded_by",
            "status",
            "raw_text",
            "extracted_data",
            "error_message",
            "created_at",
            "processed_at",
        ]

    def get_file_url(self, obj: ReceiptUpload) -> str:
        path = reverse("receipts-file", args=[obj.pk])
        request = self.context.get("request")
        return request.build_absolute_uri(path) if request else path
