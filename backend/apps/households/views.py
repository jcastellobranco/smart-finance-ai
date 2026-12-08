from django.db import transaction
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .access import IsHouseholdOwnerOrReadOnly
from .models import Household, HouseholdMember
from .serializers import HouseholdSerializer


class HouseholdViewSet(viewsets.ModelViewSet):
    serializer_class = HouseholdSerializer
    permission_classes = [IsAuthenticated, IsHouseholdOwnerOrReadOnly]

    def get_queryset(self):
        return Household.objects.filter(members__user=self.request.user).distinct()

    @transaction.atomic
    def perform_create(self, serializer):
        household = serializer.save(owner=self.request.user)

        HouseholdMember.objects.create(
            household=household,
            user=self.request.user,
            role=HouseholdMember.Role.OWNER,
        )
