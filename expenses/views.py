"""API views and the HTML dashboard."""
import logging
from typing import ClassVar

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import DatabaseError, connection
from django.views.generic import TemplateView
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.generics import CreateAPIView
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from expenses import reports
from expenses.filters import ExpenseFilter
from expenses.models import Budget, Category, Expense
from expenses.serializers import (
    BudgetSerializer,
    CategorySerializer,
    ExpenseSerializer,
    HealthSerializer,
    MonthlySummarySerializer,
    MonthQuerySerializer,
    RegisterResponseSerializer,
    RegisterSerializer,
    TrendPointSerializer,
    TrendQuerySerializer,
)

logger = logging.getLogger(__name__)



@extend_schema(tags=["auth"], summary="Create an account and get an API token",
               responses={201: RegisterResponseSerializer})
class RegisterView(CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes: ClassVar[list] = [permissions.AllowAny]
    authentication_classes: ClassVar[list] = []

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        logger.info("User registered: %s", user.username)
        return Response({"username": user.username, "token": token.key},
                        status=status.HTTP_201_CREATED)


@extend_schema(tags=["auth"], summary="Log in and get your API token", auth=[])
class LoginView(ObtainAuthToken):
    """Exchange a username and password for the user's token. No token is needed to call it."""

    authentication_classes: ClassVar[list] = []   
    parser_classes: ClassVar[list] = [JSONParser]  # JSON only
    

# CRUD endpoints (each user only ever sees their own data)
class OwnedModelViewSet(viewsets.ModelViewSet):
    """Base class: limits every query to the current user and sets the owner on create."""
    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, "swagger_fake_view", False):  # for when schema generation has no user 
            return queryset.none()
        return queryset.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


@extend_schema_view(
    list=extend_schema(tags=["categories"], summary="List your categories"),
    create=extend_schema(tags=["categories"], summary="Create a category"),
    retrieve=extend_schema(tags=["categories"], summary="Get one category"),
    update=extend_schema(tags=["categories"], summary="Replace a category"),
    partial_update=extend_schema(tags=["categories"], summary="Edit a category"),
    destroy=extend_schema(tags=["categories"],
                          summary="Delete a category (its expenses become uncategorized)"),
)
class CategoryViewSet(OwnedModelViewSet):
    http_method_names: ClassVar[list[str]] = ["get", "post", "put", "delete", "head", "options"]
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    search_fields: ClassVar[list[str]] = ["name"]
    ordering_fields: ClassVar[list[str]] = ["name", "created_at"]


@extend_schema_view(
    list=extend_schema(tags=["expenses"], summary="List your expenses (filter, search, sort)"),
    create=extend_schema(tags=["expenses"], summary="Record an expense"),
    retrieve=extend_schema(tags=["expenses"], summary="Get one expense"),
    update=extend_schema(tags=["expenses"], summary="Replace an expense"),
    destroy=extend_schema(tags=["expenses"], summary="Delete an expense"),
)
class ExpenseViewSet(OwnedModelViewSet):
    queryset = Expense.objects.select_related("category")
    serializer_class = ExpenseSerializer
    filterset_class = ExpenseFilter
    search_fields: ClassVar[list[str]] = ["title", "note"]
    ordering_fields: ClassVar[list[str]] = ["spent_on", "amount", "created_at"]


@extend_schema_view(
    list=extend_schema(tags=["budgets"], summary="List your monthly budgets"),
    create=extend_schema(tags=["budgets"], summary="Set a monthly budget for a category"),
    retrieve=extend_schema(tags=["budgets"], summary="Get one budget"),
    update=extend_schema(tags=["budgets"], summary="Replace a budget"),
    partial_update=extend_schema(tags=["budgets"], summary="Edit a budget"),
    destroy=extend_schema(tags=["budgets"], summary="Delete a budget"),
)
class BudgetViewSet(OwnedModelViewSet):
    queryset = Budget.objects.select_related("category")
    serializer_class = BudgetSerializer
    search_fields: ClassVar[list[str]] = ["month"]
    ordering_fields: ClassVar[list[str]] = ["month", "limit"]


# Reports
class MonthlySummaryView(APIView):
    @extend_schema(tags=["reports"], summary="Spending summary for one month",
                   parameters=[MonthQuerySerializer], responses=MonthlySummarySerializer)
    def get(self, request):
        query = MonthQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        selected = query.validated_data.get("month")
        month_start = (
            reports.current_month() if selected is None
            else reports.current_month().replace(year=selected["year"], month=selected["month"])
        )
        summary = reports.monthly_summary(request.user, month_start)
        return Response(MonthlySummarySerializer(summary).data)


class MonthlyTrendView(APIView):
    @extend_schema(tags=["reports"], summary="Total spending per month",
                   parameters=[TrendQuerySerializer], responses=TrendPointSerializer(many=True))
    def get(self, request):
        query = TrendQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        trend = reports.monthly_trend(request.user, query.validated_data["months"])
        return Response(TrendPointSerializer(trend, many=True).data)


# Health check
class HealthView(APIView):
    permission_classes: ClassVar[list] = [permissions.AllowAny]
    authentication_classes: ClassVar[list] = []

    @extend_schema(tags=["health"], summary="Is the service and its database up?",
                   responses={200: HealthSerializer, 503: HealthSerializer})
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except DatabaseError:
            logger.exception("Health check failed")
            return Response({"status": "error"}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({"status": "ok"})


# HTML dashboard with charts (HTML & CSS)
class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "expenses/dashboard.html"
    trend_months = 6

    def selected_month(self):
        """Month from ?month=YYYY-MM, or the current month if missing/invalid."""
        query = MonthQuerySerializer(data=self.request.GET)
        if query.is_valid() and "month" in query.validated_data:
            chosen = query.validated_data["month"]
            return reports.current_month().replace(year=chosen["year"], month=chosen["month"])
        return reports.current_month()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        month_start = self.selected_month()
        summary = reports.monthly_summary(self.request.user, month_start)
        trend = reports.monthly_trend(self.request.user, self.trend_months, end_month=month_start)

        highest = max((point["total"] for point in trend), default=0)
        for point in trend:
            point["height"] = round(float(point["total"] / highest * 100)) if highest else 0
        for budget in summary["budgets"]:
            budget["bar_width"] = min(budget["percent_used"], 100)

        context.update(
            summary=summary,
            trend=trend,
            month_label=month_start.strftime("%B %Y"),
            previous_month=reports.add_months(month_start, -1).strftime("%Y-%m"),
            next_month=reports.add_months(month_start, 1).strftime("%Y-%m"),
        )
        return context
