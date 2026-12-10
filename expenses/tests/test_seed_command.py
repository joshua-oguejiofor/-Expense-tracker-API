from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from expenses import reports
from expenses.models import Budget, Category, Expense


class SeedDemoDataTests(TestCase):
    def run_command(self, *args):
        output = StringIO()
        call_command("seed_demo_data", *args, stdout=output)
        return output.getvalue()

    def test_creates_demo_user_with_data(self):
        self.run_command()
        demo = get_user_model().objects.get(username="demo")
        self.assertTrue(demo.check_password("demo-pass-12345"))
        self.assertGreater(Expense.objects.filter(owner=demo).count(), 20)
        self.assertEqual(Category.objects.filter(owner=demo).count(), 5)
        self.assertEqual(Budget.objects.filter(owner=demo).count(), 5)

    def test_spans_the_last_six_months(self):
        self.run_command()
        months = {expense.spent_on.replace(day=1) for expense in Expense.objects.all()}
        expected = {reports.add_months(reports.current_month(), -n) for n in range(6)}
        self.assertEqual(months, expected)

    def test_running_twice_does_not_duplicate(self):
        self.run_command()
        count = Expense.objects.count()
        self.assertIn("already exists", self.run_command())
        self.assertEqual(Expense.objects.count(), count)

    def test_reset_recreates_the_data(self):
        self.run_command()
        count = Expense.objects.count()
        self.run_command("--reset")
        self.assertEqual(Expense.objects.count(), count)  # same seed, same data
        self.assertEqual(Category.objects.count(), 5)

    def test_dashboard_works_with_the_demo_data(self):
        self.run_command()
        self.client.login(username="demo", password="demo-pass-12345")
        self.assertEqual(self.client.get("/dashboard/").status_code, 200)
