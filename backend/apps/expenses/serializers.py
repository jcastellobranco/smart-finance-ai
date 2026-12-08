from rest_framework import serializers

from apps.households.access import HouseholdImmutableOnUpdateMixin, MemberHouseholdField

from .models import Expense, ExpenseCategory


class ExpenseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseCategory
        fields = ["id", "name"]


class ExpenseSerializer(HouseholdImmutableOnUpdateMixin, serializers.ModelSerializer):
    household = MemberHouseholdField()
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Expense
        fields = [
            "id", "household", "paid_by", "category", "category_name",
            "description", "merchant", "amount", "expense_date", "source", "created_at",
        ]
        read_only_fields = ["paid_by", "source", "created_at"]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value
