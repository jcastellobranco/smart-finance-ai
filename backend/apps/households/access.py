"""Household-scoped access control shared by the expense and receipt APIs."""

from django.db.models import QuerySet
from rest_framework import permissions, serializers
from rest_framework.request import Request
from rest_framework.views import APIView

from .models import Household


class MemberHouseholdField(serializers.PrimaryKeyRelatedField):
    """Accepts only households the requesting user belongs to.

    Unknown ids and households the user is not a member of fail with the same
    "invalid pk" error, so the API does not reveal which households exist.
    """

    def get_queryset(self) -> QuerySet[Household]:
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return Household.objects.none()
        return Household.objects.filter(members__user=user).distinct()


class HouseholdImmutableOnUpdateMixin:
    """Prevents moving an existing record to a different household."""

    def validate_household(self, household: Household) -> Household:
        instance = getattr(self, "instance", None)
        if instance is not None and household.pk != instance.household_id:
            raise serializers.ValidationError(
                "The household of an existing record cannot be changed."
            )
        return household


class IsHouseholdOwnerOrReadOnly(permissions.BasePermission):
    """Members may read a household; only its owner may change or delete it."""

    def has_object_permission(
        self, request: Request, view: APIView, obj: Household
    ) -> bool:
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner_id == request.user.id
