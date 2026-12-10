"""Small builders shared by the test modules."""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from expenses.models import Budget, Category, Expense

PASSWORD = "Str0ng-test-pass!"


def create_user(username="alice"):
    return get_user_model().objects.create_user(username=username, password=PASSWORD)


def create_category(owner, name="Food"):
    return Category.objects.create(owner=owner, name=name)


def create_expense(owner, amount="10.00", spent_on=date(2026, 3, 15), category=None,
                   title="Lunch", note=""):
    return Expense.objects.create(
        owner=owner, amount=Decimal(amount), spent_on=spent_on,
        category=category, title=title, note=note,
    )


def create_budget(owner, category, month=date(2026, 3, 1), limit="100.00"):
    return Budget.objects.create(owner=owner, category=category, month=month,
                                 limit=Decimal(limit))


def login_client(user):
    """An API client that is already authenticated as `user`."""
    client = APIClient()
    client.force_authenticate(user=user)
    return client
