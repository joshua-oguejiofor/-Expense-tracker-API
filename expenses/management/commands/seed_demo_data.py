"""
Fills the database with seed demo data for good dashboard Visualisation

    python manage.py seed_demo_data            # create user "demo" with 6 months worth of expenses
    python manage.py seed_demo_data --reset    # delete the demo user's data and start again(used this when needed)
"""
import random
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from expenses import reports
from expenses.models import Budget, Category, Expense

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "demo-pass-12345"
MONTHS_OF_HISTORY = 6

# category -> (monthly budget, typical expense range, example titles)
DEMO_CATEGORIES = {
    "Food": (400, (5, 60), ["Groceries", "Lunch", "Coffee", "Dinner out"]),
    "Transport": (150, (3, 40), ["Bus pass", "Taxi", "Fuel", "Train ticket"]),
    "Entertainment": (100, (8, 50), ["Cinema", "Streaming", "Concert", "Book"]),
    "Utilities": (200, (30, 120), ["Electricity", "Internet", "Water", "Phone plan"]),
    "Health": (80, (10, 70), ["Pharmacy", "Gym", "Dentist"]),
}


class Command(BaseCommand):
    help = "Create a demo user with sample categories, expenses and budgets."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true",
                            help="Delete the demo user's existing data first.")

    @transaction.atomic
    def handle(self, *args, **options):
        user, created = get_user_model().objects.get_or_create(username=DEMO_USERNAME)
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()

        if options["reset"]:
            Expense.objects.filter(owner=user).delete()
            Category.objects.filter(owner=user).delete()  # budgets are removed with them
        elif Expense.objects.filter(owner=user).exists():
            self.stdout.write("Demo data already exists. Use --reset to recreate it.")
            return

        random_source = random.Random(42)  # same data on every run
        categories = {
            name: Category.objects.create(owner=user, name=name) for name in DEMO_CATEGORIES
        }
        this_month = reports.current_month()

        expenses = []
        for months_back in range(MONTHS_OF_HISTORY):
            month_start = reports.add_months(this_month, -months_back)
            for name, (_, (low, high), titles) in DEMO_CATEGORIES.items():
                for _ in range(random_source.randint(2, 5)):
                    expenses.append(Expense(
                        owner=user,
                        category=categories[name],
                        title=random_source.choice(titles),
                        amount=Decimal(random_source.randint(low * 100, high * 100)) / 100,
                        spent_on=date(month_start.year, month_start.month,
                                      random_source.randint(1, 28)),
                    ))
        Expense.objects.bulk_create(expenses)

        Budget.objects.bulk_create(
            Budget(owner=user, category=categories[name], month=this_month, limit=budget)
            for name, (budget, _, _) in DEMO_CATEGORIES.items()
        )

        self.stdout.write(self.style.SUCCESS(
            f"Created {len(expenses)} expenses for user '{DEMO_USERNAME}' "
            f"(password: {DEMO_PASSWORD})."
        ))
