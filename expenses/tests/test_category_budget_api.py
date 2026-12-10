from datetime import date

from rest_framework.test import APITestCase

from expenses.models import Budget
from expenses.tests.helpers import (
    create_budget,
    create_category,
    create_expense,
    create_user,
    login_client,
)

CATEGORIES = "/api/v1/categories/"
BUDGETS = "/api/v1/budgets/"


class CategoryApiTests(APITestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.bob = create_user("bob")
        self.client = login_client(self.alice)

    def test_create_and_list(self):
        self.assertEqual(self.client.post(CATEGORIES, {"name": "Food"}, format="json").status_code, 201)
        names = [item["name"] for item in self.client.get(CATEGORIES).json()["results"]]
        self.assertEqual(names, ["Food"])

    def test_name_is_trimmed(self):
        response = self.client.post(CATEGORIES, {"name": "  Food  "}, format="json")
        self.assertEqual(response.json()["name"], "Food")

    def test_duplicate_name_is_rejected_case_insensitively(self):
        create_category(self.alice, "Food")
        response = self.client.post(CATEGORIES, {"name": "food"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_another_user_may_use_the_same_name(self):
        create_category(self.bob, "Food")
        self.assertEqual(self.client.post(CATEGORIES, {"name": "Food"}, format="json").status_code, 201)

    def test_blank_name_is_rejected(self):
        self.assertEqual(self.client.post(CATEGORIES, {"name": ""}, format="json").status_code, 400)

    def test_rename_to_own_current_name_is_allowed(self):
        category = create_category(self.alice, "Food")
        response = self.client.put(f"{CATEGORIES}{category.id}/", {"name": "Food"}, format="json")
        self.assertEqual(response.status_code, 200)

    def test_list_only_shows_own_categories(self):
        create_category(self.alice, "Mine")
        create_category(self.bob, "Theirs")
        names = [item["name"] for item in self.client.get(CATEGORIES).json()["results"]]
        self.assertEqual(names, ["Mine"])

    def test_cannot_touch_another_users_category(self):
        theirs = create_category(self.bob, "Theirs")
        self.assertEqual(self.client.delete(f"{CATEGORIES}{theirs.id}/").status_code, 404)

    def test_deleting_a_category_keeps_expenses_uncategorized(self):
        category = create_category(self.alice, "Food")
        expense = create_expense(self.alice, category=category)
        self.assertEqual(self.client.delete(f"{CATEGORIES}{category.id}/").status_code, 204)
        expense.refresh_from_db()
        self.assertIsNone(expense.category)


class BudgetApiTests(APITestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.bob = create_user("bob")
        self.client = login_client(self.alice)
        self.food = create_category(self.alice, "Food")

    def test_create_budget(self):
        response = self.client.post(
            BUDGETS, {"category": self.food.id, "month": "2026-03-01", "limit": "250.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["category_name"], "Food")
        self.assertEqual(Budget.objects.get().owner, self.alice)

    def test_month_is_normalised_to_the_first_day(self):
        response = self.client.post(
            BUDGETS, {"category": self.food.id, "month": "2026-03-17", "limit": "50"}, format="json"
        )
        self.assertEqual(response.json()["month"], "2026-03-01")

    def test_duplicate_budget_for_same_category_and_month_is_rejected(self):
        create_budget(self.alice, self.food, date(2026, 3, 1))
        response = self.client.post(
            BUDGETS, {"category": self.food.id, "month": "2026-03-20", "limit": "50"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_limit_must_be_positive(self):
        response = self.client.post(
            BUDGETS, {"category": self.food.id, "month": "2026-03-01", "limit": "0"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("limit", response.json())

    def test_cannot_budget_another_users_category(self):
        theirs = create_category(self.bob, "Theirs")
        response = self.client.post(
            BUDGETS, {"category": theirs.id, "month": "2026-03-01", "limit": "50"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_update_budget_limit(self):
        budget = create_budget(self.alice, self.food)
        response = self.client.patch(f"{BUDGETS}{budget.id}/", {"limit": "300.00"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["limit"], "300.00")

    def test_delete_budget(self):
        budget = create_budget(self.alice, self.food)
        self.assertEqual(self.client.delete(f"{BUDGETS}{budget.id}/").status_code, 204)

    def test_list_only_shows_own_budgets(self):
        create_budget(self.alice, self.food)
        create_budget(self.bob, create_category(self.bob, "Food"))
        self.assertEqual(self.client.get(BUDGETS).json()["count"], 1)
