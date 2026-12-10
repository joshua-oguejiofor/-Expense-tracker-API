"""Query-string filters for the expense list endpoint."""
from typing import ClassVar

import django_filters

from expenses.models import Expense


class ExpenseFilter(django_filters.FilterSet):
    """e.g. /expenses/?category=3&date_from=2026-01-01&date_to=2026-01-31&min_amount=10"""

    category = django_filters.NumberFilter(field_name="category_id")
    date_from = django_filters.DateFilter(field_name="spent_on", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="spent_on", lookup_expr="lte")
    min_amount = django_filters.NumberFilter(field_name="amount", lookup_expr="gte")
    max_amount = django_filters.NumberFilter(field_name="amount", lookup_expr="lte")

    class Meta:
        model = Expense
        fields: ClassVar[list] = []
