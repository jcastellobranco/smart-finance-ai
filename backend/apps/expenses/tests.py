from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.households.tests import make_household

from .models import Expense

User = get_user_model()


class ExpenseHouseholdMembershipTests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", password="pass12345")
        self.bob = User.objects.create_user("bob", password="pass12345")
        self.alice_home = make_household(self.alice, "Alice home")
        self.bob_home = make_household(self.bob, "Bob home")
        self.client.force_authenticate(self.alice)

    def payload(self, household):
        return {
            "household": household.id,
            "description": "Groceries",
            "amount": "12.50",
            "expense_date": "2026-12-01",
        }

    def make_expense(self):
        return Expense.objects.create(
            household=self.alice_home,
            paid_by=self.alice,
            description="Rent",
            amount="100.00",
            expense_date="2026-12-01",
        )

    def test_member_can_create_expense_in_own_household(self):
        response = self.client.post(
            "/api/expenses/", self.payload(self.alice_home), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Expense.objects.get().household, self.alice_home)

    def test_cannot_create_expense_in_household_user_is_not_member_of(self):
        response = self.client.post(
            "/api/expenses/", self.payload(self.bob_home), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("household", response.data)
        self.assertFalse(Expense.objects.filter(household=self.bob_home).exists())

    def test_cannot_move_expense_into_foreign_household_with_patch(self):
        expense = self.make_expense()
        response = self.client.patch(
            f"/api/expenses/{expense.id}/",
            {"household": self.bob_home.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        expense.refresh_from_db()
        self.assertEqual(expense.household, self.alice_home)

    def test_cannot_move_expense_into_foreign_household_with_put(self):
        expense = self.make_expense()
        response = self.client.put(
            f"/api/expenses/{expense.id}/",
            self.payload(self.bob_home),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        expense.refresh_from_db()
        self.assertEqual(expense.household, self.alice_home)

    def test_patch_with_same_household_is_allowed(self):
        expense = self.make_expense()
        response = self.client.patch(
            f"/api/expenses/{expense.id}/",
            {"household": self.alice_home.id, "amount": "120.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_cannot_read_or_delete_expense_of_foreign_household(self):
        foreign = Expense.objects.create(
            household=self.bob_home,
            paid_by=self.bob,
            description="Bob secret",
            amount="5.00",
            expense_date="2026-12-01",
        )
        url = f"/api/expenses/{foreign.id}/"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertTrue(Expense.objects.filter(id=foreign.id).exists())
        summary = self.client.get("/api/expenses/summary/")
        self.assertEqual(summary.data["total"], 0)

    def test_member_can_still_edit_own_expense(self):
        expense = self.make_expense()
        response = self.client.patch(
            f"/api/expenses/{expense.id}/",
            {"description": "Rent December"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expense.refresh_from_db()
        self.assertEqual(expense.description, "Rent December")
