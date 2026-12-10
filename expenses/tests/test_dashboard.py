from datetime import date
from unittest.mock import patch

from django.test import TestCase

from expenses.tests.helpers import (
    PASSWORD,
    create_budget,
    create_category,
    create_expense,
    create_user,
)

DASHBOARD = "/dashboard/"


class DashboardTests(TestCase):
    def setUp(self):
        self.alice = create_user("alice")
        food = create_category(self.alice, "Food")
        create_expense(self.alice, "60.00", date(2026, 3, 2), food)
        create_expense(self.alice, "25.00", date(2026, 2, 2), food)
        create_budget(self.alice, food, date(2026, 3, 1), "50.00")  # exceeded

    def test_anonymous_users_are_sent_to_login(self):
        response = self.client.get(DASHBOARD)
        self.assertRedirects(response, f"/accounts/login/?next={DASHBOARD}")

    def test_root_redirects_to_dashboard(self):
        self.assertRedirects(self.client.get("/"), "/dashboard/",
                             target_status_code=302, fetch_redirect_response=False)

    def test_login_page_and_login_flow(self):
        self.assertEqual(self.client.get("/accounts/login/").status_code, 200)
        response = self.client.post("/accounts/login/",
                                    {"username": "alice", "password": PASSWORD})
        self.assertRedirects(response, DASHBOARD, fetch_redirect_response=False)

    def test_wrong_password_shows_an_error(self):
        response = self.client.post("/accounts/login/", {"username": "alice", "password": "nope"})
        self.assertContains(response, "Wrong username or password")

    def test_dashboard_shows_the_selected_months_numbers(self):
        self.client.force_login(self.alice)
        response = self.client.get(DASHBOARD, {"month": "2026-03"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "March 2026")
        self.assertContains(response, "60.00")
        self.assertContains(response, "Food")
        self.assertContains(response, "over-text")  # the budget is exceeded
        self.assertEqual(len(response.context["trend"]), 6)

    def test_trend_bar_heights_are_relative_to_the_biggest_month(self):
        self.client.force_login(self.alice)
        trend = self.client.get(DASHBOARD, {"month": "2026-03"}).context["trend"]
        by_month = {point["month"]: point["height"] for point in trend}
        self.assertEqual(by_month["2026-03"], 100)
        self.assertEqual(by_month["2026-02"], 42)
        self.assertEqual(by_month["2026-01"], 0)

    def test_navigation_links_point_to_neighbouring_months(self):
        self.client.force_login(self.alice)
        context = self.client.get(DASHBOARD, {"month": "2026-01"}).context
        self.assertEqual(context["previous_month"], "2025-12")
        self.assertEqual(context["next_month"], "2026-02")

    def test_invalid_month_falls_back_to_current_month(self):
        self.client.force_login(self.alice)
        with patch("expenses.reports.timezone.localdate", return_value=date(2026, 3, 18)):
            response = self.client.get(DASHBOARD, {"month": "garbage"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["month_label"], "March 2026")

    def test_empty_month_shows_friendly_messages(self):
        self.client.force_login(self.alice)
        response = self.client.get(DASHBOARD, {"month": "2020-01"})
        self.assertContains(response, "No expenses recorded for this month.")
        self.assertContains(response, "No budgets set for this month.")

    def test_dashboard_never_shows_other_users_data(self):
        bob = create_user("bob")
        create_expense(bob, "777.00", date(2026, 3, 3), create_category(bob, "BobsSecret"))
        self.client.force_login(self.alice)
        response = self.client.get(DASHBOARD, {"month": "2026-03"})
        self.assertNotContains(response, "BobsSecret")
        self.assertNotContains(response, "777")

    def test_logout_requires_post_and_returns_to_login(self):
        self.client.force_login(self.alice)
        response = self.client.post("/accounts/logout/")
        self.assertRedirects(response, "/accounts/login/")
        self.assertRedirects(self.client.get(DASHBOARD), f"/accounts/login/?next={DASHBOARD}")
