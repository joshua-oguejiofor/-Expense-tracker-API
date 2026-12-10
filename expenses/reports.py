"""
Spending reports. These functions are used by both the JSON API and the
HTML dashboard, so the numbers are always the same in both places.
"""
from datetime import date
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from expenses.models import Budget, Expense

UNCATEGORIZED = "Uncategorized"
CENTS = Decimal("0.01")


def money(value):
    """Round a database sum to two decimals (None becomes 0.00)."""
    return (value or Decimal(0)).quantize(CENTS)


def current_month():
    """First day of the current month."""
    return timezone.localdate().replace(day=1)


def add_months(month_start, offset):
    """Return the first day of the month `offset` months away (negative = earlier)."""
    index = month_start.year * 12 + (month_start.month - 1) + offset
    return date(index // 12, index % 12 + 1, 1)


def _expenses_in_month(user, month_start):
    return Expense.objects.filter(
        owner=user, spent_on__gte=month_start, spent_on__lt=add_months(month_start, 1)
    )


def spending_by_category(user, month_start):
    """Total and count per category for one month, biggest first."""
    rows = (
        _expenses_in_month(user, month_start)
        .values("category_id", "category__name")
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("-total")
    )
    month_total = sum((row["total"] for row in rows), Decimal(0))
    return [
        {
            "category_id": row["category_id"],
            "category": row["category__name"] or UNCATEGORIZED,
            "total": money(row["total"]),
            "count": row["count"],
            "percentage": round(float(row["total"] / month_total * 100), 1),
        }
        for row in rows
    ]


def budget_status(user, month_start, category_totals):
    """Compare each budget of the month with what was actually spent."""
    spent_by_category = {row["category_id"]: row["total"] for row in category_totals}
    budgets = Budget.objects.filter(owner=user, month=month_start).select_related("category")
    statuses = []
    for budget in budgets:
        spent = spent_by_category.get(budget.category_id, Decimal("0.00"))
        statuses.append(
            {
                "category_id": budget.category_id,
                "category": budget.category.name,
                "limit": money(budget.limit),
                "spent": spent,
                "remaining": money(budget.limit - spent),
                "percent_used": round(float(spent / budget.limit * 100), 1),
                "over_budget": spent > budget.limit,
            }
        )
    return statuses


def monthly_summary(user, month_start):
    """Everything the summary endpoint and the dashboard show for one month."""
    by_category = spending_by_category(user, month_start)
    return {
        "month": month_start.strftime("%Y-%m"),
        "total": money(sum((row["total"] for row in by_category), Decimal(0))),
        "expense_count": sum(row["count"] for row in by_category),
        "by_category": by_category,
        "budgets": budget_status(user, month_start, by_category),
    }


def monthly_trend(user, months, end_month=None):
    """Total spending per month for the last `months` months (missing months are 0)."""
    end_month = end_month or current_month()
    first_month = add_months(end_month, -(months - 1))
    rows = (
        Expense.objects.filter(
            owner=user, spent_on__gte=first_month, spent_on__lt=add_months(end_month, 1)
        )
        .annotate(month=TruncMonth("spent_on"))
        .values("month")
        .annotate(total=Sum("amount"))
        .order_by("month")
    )
    totals = {row["month"]: row["total"] for row in rows}
    return [
        {"month": month.strftime("%Y-%m"), "total": money(totals.get(month))}
        for month in (add_months(first_month, step) for step in range(months))
    ]
