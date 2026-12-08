from rest_framework import serializers

from apps.households.access import HouseholdImmutableOnUpdateMixin, MemberHouseholdField

from .models import ReceiptUpload


class ReceiptUploadSerializer(
    HouseholdImmutableOnUpdateMixin, serializers.ModelSerializer
):
    household = MemberHouseholdField()

    class Meta:
        model = ReceiptUpload
        fields = [
            "id",
            "household",
            "uploaded_by",
            "file",
            "status",
            "raw_text",
            "extracted_data",
            "error_message",
            "created_at",
            "processed_at",
        ]
        read_only_fields = [
            "uploaded_by",
            "status",
            "raw_text",
            "extracted_data",
            "error_message",
            "created_at",
            "processed_at",
        ]
