from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from expenses.models import Expense
from expenses.tests.helpers import (
    create_budget,
    create_category,
    create_expense,
    create_user,
)


class CategoryModelTests(TestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.bob = create_user("bob")

    def test_string_representation_is_the_name(self):
        self.assertEqual(str(create_category(self.alice, "Food")), "Food")

    def test_name_is_unique_per_owner(self):
        create_category(self.alice, "Food")
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_category(self.alice, "Food")

    def test_two_users_can_use_the_same_name(self):
        create_category(self.alice, "Food")
        create_category(self.bob, "Food")  # does not raise

    def test_deleting_a_category_keeps_its_expenses(self):
        category = create_category(self.alice)
        expense = create_expense(self.alice, category=category)
        category.delete()
        expense.refresh_from_db()
        self.assertIsNone(expense.category)


class ExpenseModelTests(TestCase):
    def setUp(self):
        self.alice = create_user()

    def test_string_representation(self):
        self.assertEqual(str(create_expense(self.alice, "12.50", title="Taxi")), "Taxi (12.50)")

    def test_database_rejects_zero_or_negative_amounts(self):
        for bad_amount in ("0.00", "-5.00"):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Expense.objects.create(owner=self.alice, title="Bad", amount=Decimal(bad_amount))

    def test_default_order_is_newest_first(self):
        old = create_expense(self.alice, spent_on=date(2026, 1, 1))
        new = create_expense(self.alice, spent_on=date(2026, 2, 1))
        self.assertEqual(list(Expense.objects.all()), [new, old])

    def test_deleting_a_user_deletes_their_expenses(self):
        create_expense(self.alice)
        self.alice.delete()
        self.assertEqual(Expense.objects.count(), 0)


class BudgetModelTests(TestCase):
    def setUp(self):
        self.alice = create_user()
        self.category = create_category(self.alice)

    def test_one_budget_per_category_and_month(self):
        create_budget(self.alice, self.category, date(2026, 3, 1))
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_budget(self.alice, self.category, date(2026, 3, 1))

    def test_same_category_can_have_budgets_in_different_months(self):
        create_budget(self.alice, self.category, date(2026, 3, 1))
        create_budget(self.alice, self.category, date(2026, 4, 1))  # does not raise

    def test_limit_must_be_positive(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_budget(self.alice, self.category, limit="0.00")

    def test_string_representation(self):
        budget = create_budget(self.alice, self.category, date(2026, 3, 1), "100.00")
        self.assertEqual(str(budget), "Food 2026-03: 100.00")
