from datetime import date
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from expenses import reports
from expenses.tests.helpers import (
    create_budget,
    create_category,
    create_expense,
    create_user,
    login_client,
)

SUMMARY = "/api/v1/reports/summary/"
TREND = "/api/v1/reports/trend/"
MARCH = date(2026, 3, 1)


class MonthMathTests(SimpleTestCase):
    def test_add_months_moves_forward_and_back_across_years(self):
        self.assertEqual(reports.add_months(date(2026, 11, 1), 3), date(2027, 2, 1))
        self.assertEqual(reports.add_months(date(2026, 2, 1), -3), date(2025, 11, 1))
        self.assertEqual(reports.add_months(date(2026, 5, 1), 0), date(2026, 5, 1))
        self.assertEqual(reports.add_months(date(2026, 12, 1), 1), date(2027, 1, 1))


class MonthlySummaryTests(APITestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.client = login_client(self.alice)
        self.food = create_category(self.alice, "Food")
        self.fun = create_category(self.alice, "Fun")

        create_expense(self.alice, "60.00", date(2026, 3, 2), self.food)
        create_expense(self.alice, "40.00", date(2026, 3, 31), self.food)    # last day counts
        create_expense(self.alice, "30.00", date(2026, 3, 15), self.fun)
        create_expense(self.alice, "70.00", date(2026, 3, 20), None)
        create_expense(self.alice, "999.00", date(2026, 4, 1), self.food)    # next month
        create_expense(self.alice, "999.00", date(2026, 2, 28), self.food)   # previous month

    def get_summary(self, month="2026-03"):
        return self.client.get(SUMMARY, {"month": month})

    def test_totals_and_count(self):
        body = self.get_summary().json()
        self.assertEqual(body["month"], "2026-03")
        self.assertEqual(body["total"], "200.00")
        self.assertEqual(body["expense_count"], 4)

    def test_breakdown_by_category_is_sorted_with_percentages(self):
        rows = self.get_summary().json()["by_category"]
        self.assertEqual([row["category"] for row in rows], ["Food", "Uncategorized", "Fun"])
        self.assertEqual([row["total"] for row in rows], ["100.00", "70.00", "30.00"])
        self.assertEqual([row["percentage"] for row in rows], [50.0, 35.0, 15.0])
        self.assertEqual(rows[0]["count"], 2)
        self.assertIsNone(rows[1]["category_id"])

    def test_budget_under_limit(self):
        create_budget(self.alice, self.fun, MARCH, "100.00")
        budget = self.get_summary().json()["budgets"][0]
        self.assertEqual(budget["spent"], "30.00")
        self.assertEqual(budget["remaining"], "70.00")
        self.assertEqual(budget["percent_used"], 30.0)
        self.assertFalse(budget["over_budget"])

    def test_budget_over_limit(self):
        create_budget(self.alice, self.food, MARCH, "80.00")
        budget = self.get_summary().json()["budgets"][0]
        self.assertEqual(budget["remaining"], "-20.00")
        self.assertEqual(budget["percent_used"], 125.0)
        self.assertTrue(budget["over_budget"])

    def test_budget_with_no_spending_shows_zero_spent(self):
        empty = create_category(self.alice, "Empty")
        create_budget(self.alice, empty, MARCH, "50.00")
        budget = self.get_summary().json()["budgets"][0]
        self.assertEqual(budget["spent"], "0.00")
        self.assertEqual(budget["percent_used"], 0.0)

    def test_budgets_of_other_months_are_ignored(self):
        create_budget(self.alice, self.food, date(2026, 4, 1), "80.00")
        self.assertEqual(self.get_summary().json()["budgets"], [])

    def test_month_without_expenses_is_all_zero(self):
        body = self.get_summary("2020-01").json()
        self.assertEqual(body["total"], "0.00")
        self.assertEqual(body["expense_count"], 0)
        self.assertEqual(body["by_category"], [])

    def test_other_users_expenses_are_excluded(self):
        bob = create_user("bob")
        create_expense(bob, "500.00", date(2026, 3, 5))
        self.assertEqual(self.get_summary().json()["total"], "200.00")

    def test_invalid_month_is_400(self):
        for bad in ("2026-13", "2026-3", "March", "2026-00", "26-03"):
            self.assertEqual(self.get_summary(bad).status_code, 400, bad)

    def test_month_defaults_to_current_month(self):
        with patch("expenses.reports.timezone.localdate", return_value=date(2026, 3, 18)):
            body = self.client.get(SUMMARY).json()
        self.assertEqual(body["month"], "2026-03")
        self.assertEqual(body["total"], "200.00")


class MonthlyTrendTests(APITestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.client = login_client(self.alice)
        create_expense(self.alice, "10.00", date(2026, 1, 10))
        create_expense(self.alice, "15.50", date(2026, 1, 20))
        create_expense(self.alice, "40.00", date(2026, 3, 5))

    def get_trend(self, **params):
        with patch("expenses.reports.timezone.localdate", return_value=date(2026, 3, 18)):
            return self.client.get(TREND, params)

    def test_zero_fills_missing_months_in_order(self):
        body = self.get_trend(months=4).json()
        self.assertEqual(
            body,
            [{"month": "2025-12", "total": "0.00"}, {"month": "2026-01", "total": "25.50"},
             {"month": "2026-02", "total": "0.00"}, {"month": "2026-03", "total": "40.00"}],
        )

    def test_default_is_six_months(self):
        self.assertEqual(len(self.get_trend().json()), 6)

    def test_months_limits(self):
        self.assertEqual(self.get_trend(months=0).status_code, 400)
        self.assertEqual(self.get_trend(months=25).status_code, 400)
        self.assertEqual(self.get_trend(months="abc").status_code, 400)
        self.assertEqual(len(self.get_trend(months=24).json()), 24)

    def test_only_own_expenses_are_counted(self):
        create_expense(create_user("bob"), "500.00", date(2026, 3, 5))
        self.assertEqual(self.get_trend(months=1).json()[0]["total"], "40.00")
