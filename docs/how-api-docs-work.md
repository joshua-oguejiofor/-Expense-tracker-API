# How the Swagger Docs Are Generated

The pages at `/docs/` and `/redoc/` are not written by hand. They are built from the code by [drf-spectacular](https://drf-spectacular.readthedocs.io/), so they cannot drift away from what the API really does.

## Three URLs, one schema

| URL | What it is |
|---|---|
| `/api/schema/` | The OpenAPI 3 document, as YAML |
| `/docs/` | Swagger UI, reads the schema and lets you try requests |
| `/redoc/` | ReDoc, reads the same schema and shows it as a reference page |

They are three lines in `config/urls.py`:

```python
path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
path("redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
```

`drf_spectacular_sidecar` serves the Swagger UI and ReDoc files from the installed package, so the pages work without internet access. That is what `SWAGGER_UI_DIST: "SIDECAR"` and `REDOC_DIST: "SIDECAR"` in the settings are for.

## Where each part of the schema comes from

When `/api/schema/` is requested, drf-spectacular walks the URL patterns and reads the code:

| In the docs | Read from |
|---|---|
| Paths and methods | `urls.py` and the router. A `ModelViewSet` gives list, create, retrieve, update, partial update and destroy |
| Request and response fields, types, "required" | the serializer (`serializers.py`) |
| Field limits, for example max length 120 | model and serializer field options |
| Query parameters for expenses | `ExpenseFilter`, the search and ordering fields, and the pagination class |
| Help text on fields | `help_text` on model and serializer fields |
| The padlock and Authorize dialog | `DEFAULT_AUTHENTICATION_CLASSES` plus the extension in `authentication.py` |
| Page title and description | `SPECTACULAR_SETTINGS` |

Because of that, adding a field to a serializer adds it to the docs with no further work.

## What had to be written by hand

The automatic part leaves some gaps. These are filled with decorators from `drf_spectacular.utils`.

**Titles and tags.** `@extend_schema_view` labels each action of a viewset:

```python
@extend_schema_view(
    list=extend_schema(tags=["categories"], summary="List your categories"),
    create=extend_schema(tags=["categories"], summary="Create a category"),
    ...
)
class CategoryViewSet(OwnedModelViewSet):
```

Tags group the endpoints in the page. Summaries are the one-line titles.

**Plain `APIView`s.** The report views are not viewsets, so the serializers are named explicitly:

```python
@extend_schema(tags=["reports"], summary="Spending summary for one month",
               parameters=[MonthQuerySerializer], responses=MonthlySummarySerializer)
def get(self, request): ...
```

`parameters=[MonthQuerySerializer]` is how `?month=` appears in the docs, and `responses=` is how the response shape is known. The same serializers are used to produce the JSON, so the documentation and the behaviour use one definition.

**No padlock on open endpoints.** Login has `auth=[]` in its `extend_schema`. Register and health have `authentication_classes = []`, which has the same effect in the docs.

**Registration response.** `RegisterView` builds its response by hand, so `responses={201: RegisterResponseSerializer}` tells the docs what it looks like.

**Authentication.** DRF does not tell drf-spectacular what a custom authentication class means. `BearerTokenAuthenticationScheme` in `expenses/authentication.py` does:

```python
class BearerTokenAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "expenses.authentication.BearerTokenAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "description": "..."}
```

Declaring the scheme as `http` / `bearer` is what makes Swagger show a single box and add the word `Bearer` itself.

## Settings

```python
SPECTACULAR_SETTINGS = {
    "TITLE": "Expense Tracker API",
    "DESCRIPTION": "...",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,                       # keep the schema out of itself
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True},  # remember the token on refresh
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
}
```

## One detail in the viewsets

`OwnedModelViewSet.get_queryset()` uses `self.request.user`. During schema generation there is no real request, so drf-spectacular sets `swagger_fake_view = True` on the view. The code checks for it and returns an empty queryset:

```python
if getattr(self, "swagger_fake_view", False):
    return queryset.none()
```

Without that line, generating the schema would fail with an error about the user.

## Checking the schema

```bash
python manage.py spectacular --validate --fail-on-warn
```

This builds the schema and fails on any warning, for example an endpoint with no serializer. To save a copy of the schema as a file:

```bash
python manage.py spectacular --file schema.yml
```

## Adding a new endpoint

1. Write the serializer.
2. Write the view and add the route.
3. Add `@extend_schema(tags=[...], summary="...")`. Name `responses=` and `parameters=` where the view is a plain `APIView`.
4. Run the validate command above.
5. Open `/docs/` and try it.
