from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Household, HouseholdMember

User = get_user_model()


def make_household(owner, name="Home"):
    household = Household.objects.create(name=name, owner=owner)
    HouseholdMember.objects.create(
        household=household, user=owner, role=HouseholdMember.Role.OWNER
    )
    return household


class HouseholdOwnerOnlyMutationTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", password="pass12345")
        self.member = User.objects.create_user("member", password="pass12345")
        self.household = make_household(self.owner)
        HouseholdMember.objects.create(
            household=self.household,
            user=self.member,
            role=HouseholdMember.Role.MEMBER,
        )
        self.url = f"/api/households/{self.household.id}/"

    def test_member_can_read_household(self):
        self.client.force_authenticate(self.member)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_non_owner_member_cannot_rename_household(self):
        self.client.force_authenticate(self.member)
        response = self.client.patch(self.url, {"name": "Hijacked"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.household.refresh_from_db()
        self.assertEqual(self.household.name, "Home")

    def test_non_owner_member_cannot_delete_household(self):
        self.client.force_authenticate(self.member)
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Household.objects.filter(id=self.household.id).exists())

    def test_owner_can_rename_household(self):
        self.client.force_authenticate(self.owner)
        response = self.client.patch(self.url, {"name": "New name"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.household.refresh_from_db()
        self.assertEqual(self.household.name, "New name")

    def test_non_member_cannot_see_or_modify_household(self):
        outsider = User.objects.create_user("outsider", password="pass12345")
        self.client.force_authenticate(outsider)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(
            self.client.patch(self.url, {"name": "x"}, format="json").status_code, 404
        )
        self.assertEqual(self.client.delete(self.url).status_code, 404)
        self.household.refresh_from_db()
        self.assertEqual(self.household.name, "Home")

    def test_owner_can_delete_household(self):
        self.client.force_authenticate(self.owner)
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Household.objects.filter(id=self.household.id).exists())
