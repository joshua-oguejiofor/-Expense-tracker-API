from django.contrib import admin

from expenses.models import Budget, Category, Expense


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "created_at")
    list_filter = ("owner",)
    search_fields = ("name",)


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("title", "amount", "category", "spent_on", "owner")
    list_filter = ("category", "owner")
    search_fields = ("title", "note")
    date_hierarchy = "spent_on"


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("category", "month", "limit", "owner")
    list_filter = ("owner",)
