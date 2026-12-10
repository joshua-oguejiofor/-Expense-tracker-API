"""Serializers: validate incoming JSON and outgoing JSON."""
from typing import ClassVar

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from expenses.models import Budget, Category, Expense

User = get_user_model()


# Helpers
class UserCategoryField(serializers.PrimaryKeyRelatedField):
    """A category id that must belong to the logged-in user (others look "not found")."""

    def get_queryset(self):
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return Category.objects.none()
        return Category.objects.filter(owner=request.user)


# Authentication
class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def validate(self, attrs):
        candidate = User(username=attrs["username"], email=attrs.get("email", ""))
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": list(error.messages)})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data.get("email", ""),
            password=validated_data["password"],
        )


class RegisterResponseSerializer(serializers.Serializer):
    username = serializers.CharField()
    token = serializers.CharField()


# Categories, expenses, budgets
class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields: ClassVar[list[str]] = ["id", "name", "created_at"]
        read_only_fields: ClassVar[list[str]] = ["id", "created_at"]

    def validate_name(self, value):
        value = value.strip()
        owner = self.context["request"].user
        duplicates = Category.objects.filter(owner=owner, name__iexact=value)
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError("You already have a category with this name.")
        return value


class ExpenseSerializer(serializers.ModelSerializer):
    category = UserCategoryField(required=False, allow_null=True)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = Expense
        fields: ClassVar[list[str]] = ["id", "title", "amount", "category", "category_name", "spent_on",
                  "note", "created_at", "updated_at"]
        read_only_fields: ClassVar[list[str]] = ["id", "created_at", "updated_at"]


class BudgetSerializer(serializers.ModelSerializer):
    category = UserCategoryField()
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Budget
        fields: ClassVar[list[str]] = ["id", "category", "category_name", "month", "limit", "created_at"]
        read_only_fields: ClassVar[list[str]] = ["id", "created_at"]

    def validate_month(self, value):
        """A budget always applies to a whole month, so store the first day."""
        return value.replace(day=1)

    def validate(self, attrs):
        owner = self.context["request"].user
        category = attrs.get("category", getattr(self.instance, "category", None))
        month = attrs.get("month", getattr(self.instance, "month", None))
        duplicates = Budget.objects.filter(owner=owner, category=category, month=month)
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError(
                "A budget for this category and month already exists."
            )
        return attrs


# Reports
class MonthQuerySerializer(serializers.Serializer):
    month = serializers.RegexField(
        r"^\d{4}-(0[1-9]|1[0-2])$", required=False,
        help_text="Month as YYYY-MM. Defaults to the current month.",
    )

    def validate_month(self, value):
        year, month = value.split("-")
        return {"year": int(year), "month": int(month)}


class TrendQuerySerializer(serializers.Serializer):
    months = serializers.IntegerField(
        required=False, default=6, min_value=1, max_value=24,
        help_text="How many months to include, ending with the current month (1-24).",
    )


class CategoryTotalSerializer(serializers.Serializer):
    category_id = serializers.IntegerField(allow_null=True)
    category = serializers.CharField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    count = serializers.IntegerField()
    percentage = serializers.FloatField()


class BudgetStatusSerializer(serializers.Serializer):
    category_id = serializers.IntegerField()
    category = serializers.CharField()
    limit = serializers.DecimalField(max_digits=12, decimal_places=2)
    spent = serializers.DecimalField(max_digits=12, decimal_places=2)
    remaining = serializers.DecimalField(max_digits=12, decimal_places=2)
    percent_used = serializers.FloatField()
    over_budget = serializers.BooleanField()


class MonthlySummarySerializer(serializers.Serializer):
    month = serializers.CharField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    expense_count = serializers.IntegerField()
    by_category = CategoryTotalSerializer(many=True)
    budgets = BudgetStatusSerializer(many=True)


class TrendPointSerializer(serializers.Serializer):
    month = serializers.CharField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)


class HealthSerializer(serializers.Serializer):
    status = serializers.CharField()
