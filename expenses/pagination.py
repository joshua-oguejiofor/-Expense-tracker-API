from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """`?page=2&page_size=50` pagination (default 20 per page, at most 100)."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
