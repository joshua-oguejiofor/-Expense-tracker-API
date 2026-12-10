from datetime import date

from rest_framework.test import APITestCase

from expenses.models import Expense
from expenses.tests.helpers import (
    create_category,
    create_expense,
    create_user,
    login_client,
)

URL = "/api/v1/expenses/"


class ExpenseCrudTests(APITestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.bob = create_user("bob")
        self.client = login_client(self.alice)
        self.food = create_category(self.alice, "Food")

    def test_create_expense(self):
        response = self.client.post(URL, {
            "title": "Groceries", "amount": "45.30", "category": self.food.id,
            "spent_on": "2026-03-10", "note": "Weekly shop",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["amount"], "45.30")
        self.assertEqual(body["category_name"], "Food")
        self.assertEqual(Expense.objects.get(pk=body["id"]).owner, self.alice)

    def test_category_is_optional(self):
        response = self.client.post(URL, {"title": "Gift", "amount": "20"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.json()["category"])
        self.assertIsNone(response.json()["category_name"])

    def test_spent_on_defaults_to_today(self):
        response = self.client.post(URL, {"title": "Gift", "amount": "20"}, format="json")
        self.assertIsNotNone(response.json()["spent_on"])

    def test_owner_cannot_be_set_from_the_request(self):
        response = self.client.post(URL, {"title": "Gift", "amount": "20", "owner": self.bob.id},
                                    format="json")
        self.assertEqual(Expense.objects.get(pk=response.json()["id"]).owner, self.alice)

    def test_invalid_amounts_are_rejected(self):
        for bad_amount in ("0", "-1", "abc", "12.345", "99999999999"):
            response = self.client.post(URL, {"title": "Bad", "amount": bad_amount}, format="json")
            self.assertEqual(response.status_code, 400, bad_amount)
            self.assertIn("amount", response.json())

    def test_title_and_amount_are_required(self):
        response = self.client.post(URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {"title", "amount"})

    def test_invalid_date_is_rejected(self):
        response = self.client.post(
            URL, {"title": "Bad", "amount": "5", "spent_on": "2026-13-45"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_cannot_use_another_users_category(self):
        bobs_category = create_category(self.bob, "Secret")
        response = self.client.post(
            URL, {"title": "Sneaky", "amount": "5", "category": bobs_category.id}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("category", response.json())

    def test_retrieve_update_and_delete(self):
        expense = create_expense(self.alice, "10.00", title="Old title")

        got = self.client.get(f"{URL}{expense.id}/")
        self.assertEqual(got.status_code, 200)
        self.assertEqual(got.json()["title"], "Old title")

        patched = self.client.patch(f"{URL}{expense.id}/", {"title": "New title"}, format="json")
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["title"], "New title")
        self.assertEqual(patched.json()["amount"], "10.00")

        replaced = self.client.put(
            f"{URL}{expense.id}/", {"title": "Replaced", "amount": "99.99"}, format="json"
        )
        self.assertEqual(replaced.json()["amount"], "99.99")

        self.assertEqual(self.client.delete(f"{URL}{expense.id}/").status_code, 204)
        self.assertEqual(self.client.get(f"{URL}{expense.id}/").status_code, 404)

    def test_unknown_expense_is_404(self):
        self.assertEqual(self.client.get(f"{URL}99999/").status_code, 404)


class ExpenseIsolationTests(APITestCase):
    """Users must never see or change each other's data."""

    def setUp(self):
        self.alice = create_user("alice")
        self.bob = create_user("bob")
        self.bobs_expense = create_expense(self.bob, title="Bob's secret")
        self.client = login_client(self.alice)

    def test_list_only_contains_own_expenses(self):
        create_expense(self.alice, title="Mine")
        titles = [item["title"] for item in self.client.get(URL).json()["results"]]
        self.assertEqual(titles, ["Mine"])

    def test_other_users_expense_looks_like_it_does_not_exist(self):
        detail = f"{URL}{self.bobs_expense.id}/"
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.patch(detail, {"title": "Hacked"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)
        self.bobs_expense.refresh_from_db()
        self.assertEqual(self.bobs_expense.title, "Bob's secret")


class ExpenseListTests(APITestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.client = login_client(self.alice)
        self.food = create_category(self.alice, "Food")
        self.travel = create_category(self.alice, "Travel")
        create_expense(self.alice, "5.00", date(2026, 1, 5), self.food, "Coffee", "morning latte")
        create_expense(self.alice, "50.00", date(2026, 2, 10), self.food, "Groceries")
        create_expense(self.alice, "120.00", date(2026, 2, 20), self.travel, "Train ticket")
        create_expense(self.alice, "8.00", date(2026, 3, 1), None, "Stamps")

    def titles(self, **params):
        return [item["title"] for item in self.client.get(URL, params).json()["results"]]

    def test_default_order_is_newest_first(self):
        self.assertEqual(self.titles(), ["Stamps", "Train ticket", "Groceries", "Coffee"])

    def test_filter_by_category(self):
        self.assertEqual(sorted(self.titles(category=self.food.id)), ["Coffee", "Groceries"])

    def test_filter_by_date_range(self):
        self.assertEqual(sorted(self.titles(date_from="2026-02-01", date_to="2026-02-28")),
                         ["Groceries", "Train ticket"])

    def test_filter_by_amount_range(self):
        self.assertEqual(sorted(self.titles(min_amount="6", max_amount="60")),
                         ["Groceries", "Stamps"])

    def test_search_matches_title_and_note(self):
        self.assertEqual(self.titles(search="train"), ["Train ticket"])
        self.assertEqual(self.titles(search="latte"), ["Coffee"])

    def test_ordering_by_amount(self):
        self.assertEqual(self.titles(ordering="-amount")[0], "Train ticket")
        self.assertEqual(self.titles(ordering="amount")[0], "Coffee")

    def test_invalid_filter_value_is_400(self):
        response = self.client.get(URL, {"date_from": "not-a-date"})
        self.assertEqual(response.status_code, 400)

    def test_filters_combine(self):
        self.assertEqual(self.titles(category=self.food.id, min_amount="10"), ["Groceries"])


class ExpensePaginationTests(APITestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.client = login_client(self.alice)
        for number in range(25):
            create_expense(self.alice, "1.00", title=f"Item {number}")

    def test_default_page_size_is_20(self):
        body = self.client.get(URL).json()
        self.assertEqual(body["count"], 25)
        self.assertEqual(len(body["results"]), 20)
        self.assertIsNotNone(body["next"])
        self.assertIsNone(body["previous"])

    def test_second_page_has_the_rest(self):
        body = self.client.get(URL, {"page": 2}).json()
        self.assertEqual(len(body["results"]), 5)
        self.assertIsNone(body["next"])

    def test_page_size_is_adjustable_and_capped(self):
        self.assertEqual(len(self.client.get(URL, {"page_size": 5}).json()["results"]), 5)
        for number in range(100):
            create_expense(self.alice, "1.00", title=f"More {number}")
        self.assertEqual(len(self.client.get(URL, {"page_size": 1000}).json()["results"]), 100)

    def test_page_out_of_range_is_404(self):
        self.assertEqual(self.client.get(URL, {"page": 99}).status_code, 404)
