from django.urls import include, path
from rest_framework.routers import DefaultRouter

from expenses import views

router = DefaultRouter()
router.register("categories", views.CategoryViewSet, basename="category")
router.register("expenses", views.ExpenseViewSet, basename="expense")
router.register("budgets", views.BudgetViewSet, basename="budget")

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view(), name="auth-register"),
    path("auth/login/", views.LoginView.as_view(), name="auth-login"),
    path("reports/summary/", views.MonthlySummaryView.as_view(), name="report-summary"),
    path("reports/trend/", views.MonthlyTrendView.as_view(), name="report-trend"),
    path("health/", views.HealthView.as_view(), name="health"),
    path("", include(router.urls)),
]
