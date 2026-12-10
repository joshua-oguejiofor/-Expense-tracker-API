# How the Automatic API Documentation Works

Open `http://localhost:8000/docs/` and you get a full interactive page listing every
endpoint, with the fields, examples and a **Try it out** button. Nobody wrote that page by
hand. It is generated from the code. This chapter explains how, and how it was set up here.

## The short answer

Automatic API docs are not only a FastAPI feature. Django can do it too. The difference is
only *who* does the work:

| | FastAPI | Django REST Framework (this project) |
|---|---|---|
| Docs generator | Built in | Add-on package: **drf-spectacular** |
| What it reads | Python type hints | URLs, views and serializers |
| Swagger UI page | `/docs` | `/docs/` |
| Output format | OpenAPI | OpenAPI (the same standard) |

Both produce the same standard format (OpenAPI), so the pages look and behave the same.

## The three pieces

| Piece | What it is | Where you see it |
|---|---|---|
| **OpenAPI schema** | A machine-readable description of your API: every URL, method, field and response. Think of it as the menu. | `/api/schema/` |
| **drf-spectacular** | The tool that *writes* that schema by reading your Django code. | Runs inside the app |
| **Swagger UI / ReDoc** | Web pages that *read* the schema and draw the interactive documentation. | `/docs/` and `/redoc/` |

How they connect:

```
Your code (urls, views, serializers)
        │   drf-spectacular reads it
        ▼
OpenAPI schema          →  /api/schema/
        │   Swagger UI / ReDoc read it
        ▼
Interactive page        →  /docs/   and   /redoc/
```

Because the page is built from the code, **it cannot go out of date**. Add a field to a
serializer and it appears in the docs on the next reload.

## How it was set up in this project

Seven steps. Each shows the real code and the file it lives in.

### Step 1: Install the packages

`requirements.txt`

```text
drf-spectacular==0.30.0
drf-spectacular-sidecar==2026.10.1
```

`drf-spectacular-sidecar` ships the Swagger UI files inside the package, so the docs page
works without internet access.

### Step 2: Register them as Django apps

`config/settings.py`

```python
INSTALLED_APPS = [
    ...
    "rest_framework",
    "rest_framework.authtoken",
    "django_filters",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "expenses",
]
```

### Step 3: Tell Django REST Framework to use it

`config/settings.py`

```python
REST_FRAMEWORK = {
    ...
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}
```

This one line says: "when you need to describe an endpoint, use drf-spectacular."

### Step 4: Give the docs a title and settings

`config/settings.py`

```python
SPECTACULAR_SETTINGS = {
    "TITLE": "Expense Tracker API",
    "DESCRIPTION": "Track personal expenses, set monthly budgets ... "
                   "Authenticate with `Authorization: Bearer <token>`.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True},
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
}
```

`TITLE`, `DESCRIPTION` and `VERSION` appear at the top of the docs page.
`SIDECAR` means "load the Swagger files from the installed package, not from the internet."
`persistAuthorization` makes Swagger remember the token you pasted into **Authorize**, even after a page refresh.

### Step 5: Add the three URLs

`config/urls.py`

```python
from drf_spectacular.views import (
    SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView,
)

urlpatterns = [
    ...
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
```

| URL | View | Result |
|---|---|---|
| `/api/schema/` | `SpectacularAPIView` | The raw OpenAPI schema (YAML; add `?format=json` for JSON) |
| `/docs/` | `SpectacularSwaggerView` | Swagger UI: interactive, with **Try it out** |
| `/redoc/` | `SpectacularRedocView` | ReDoc: a clean, read-only reference |

At this point the docs already work. Steps 6 and 7 make them nicer and keep them correct.

### Step 6: Label the endpoints

Without help, drf-spectacular groups everything under one heading and uses generic names.
The `@extend_schema` decorator adds a **tag** (the group heading) and a **summary** (the
one-line description).

`expenses/views.py`

```python
@extend_schema_view(
    list=extend_schema(tags=["expenses"], summary="List your expenses (filter, search, sort)"),
    create=extend_schema(tags=["expenses"], summary="Record an expense"),
    retrieve=extend_schema(tags=["expenses"], summary="Get one expense"),
    update=extend_schema(tags=["expenses"], summary="Replace an expense"),
    partial_update=extend_schema(tags=["expenses"], summary="Edit an expense"),
    destroy=extend_schema(tags=["expenses"], summary="Delete an expense"),
)
class ExpenseViewSet(OwnedModelViewSet):
    ...
```

Result: Swagger shows an **expenses** section with six clearly named operations.

For a view that is not a standard ViewSet, the decorator also describes the inputs and outputs:

```python
class MonthlySummaryView(APIView):
    @extend_schema(tags=["reports"], summary="Spending summary for one month",
                   parameters=[MonthQuerySerializer], responses=MonthlySummarySerializer)
    def get(self, request):
        ...
```

`parameters` becomes the `?month=` box, and `responses` becomes the example response.

### Step 7: Check the schema is clean

```bash
python manage.py spectacular --validate --fail-on-warn --file schema.yml
```

This writes the schema to a file and **fails if anything is wrong or ambiguous**. The GitHub
Actions workflow (`.github/workflows/tests.yml`) runs it on every push, so a broken doc fails
the build.

## How drf-spectacular figures things out

It reads your code and translates it:

| It reads this in your code                   | And shows this in the docs                           |
|----------------------------------------------|------------------------------------------------------|
| `urls.py` and the router                     | The list of paths (`/api/v1/expenses/{id}/`)         |
| ViewSet actions (`list`, `create`, ...)      | The HTTP methods (GET, POST, PUT, PATCH, DELETE)     |
| Serializer fields                            | Request and response fields and their types          |
| `required=False`, `read_only=True`, `max_length=50` | Required marks, read-only marks, limits       |
| `help_text` on fields                        | Field descriptions                                   |
| Filter backends and pagination class         | Query parameters (`search`, `ordering`, `page`, ...) |
| `authentication_classes`                     | The padlock and the **Authorize** button            |
| `@extend_schema`                             | Tags, summaries, extra parameters, response types    |

## Teaching it about a custom authentication class

drf-spectacular knows DRF's built-in authentication classes. This project uses its own small
class (`BearerTokenAuthentication`), so a few lines tell drf-spectacular how to describe it.
This is what gives Swagger a single **Authorize** box where you paste only the token.

`expenses/authentication.py`

```python
class BearerTokenAuthentication(TokenAuthentication):
    keyword = "Bearer"          # the header is: Authorization: Bearer <token>


class BearerTokenAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "expenses.authentication.BearerTokenAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer",
                "description": "Paste only the token. Swagger adds the word Bearer for you."}
```

Swagger treats the `http` + `bearer` type specially: it shows one box and adds the word
`Bearer` in front of whatever you paste.

## One detail worth knowing

When drf-spectacular builds the schema it inspects each view **without a real user**. A view
that filters data by `request.user` would crash. This project's base class handles it:

`expenses/views.py`

```python
class OwnedModelViewSet(viewsets.ModelViewSet):
    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, "swagger_fake_view", False):   # schema generation has no user
            return queryset.none()
        return queryset.filter(owner=self.request.user)
```

`swagger_fake_view` is `True` only while the schema is being generated.

## What you can do with the docs page

1. **Read:** every endpoint, its fields and example responses.
2. **Try it out:** click an endpoint, then **Try it out**, fill in values and **Execute**. It
   sends a real request and shows the real response.
3. **Authorize:** supply your token once so protected endpoints work. See the
   *Authentication Explained* chapter.
4. **Download the schema:** `/api/schema/` can be fed to tools that generate client code
   (for example for a mobile app) or imported into Postman.

> **Note:** the docs pages themselves are public. Anyone who can reach the server can read them.
> They show what the API looks like, not anyone's data.

## Quick reference

| I want to...                         | Do this                                                       |
|--------------------------------------|---------------------------------------------------------------|
| Read the docs                        | Open `/docs/` (Swagger) or `/redoc/`                          |
| Get the raw schema                   | Open `/api/schema/` or run `python manage.py spectacular --file schema.yml` |
| Check the docs for mistakes          | `python manage.py spectacular --validate --fail-on-warn --file schema.yml` |
| Rename a group or summary            | Edit `@extend_schema(tags=..., summary=...)` in `views.py`    |
| Add a description to a field         | Add `help_text="..."` to the serializer field                 |
| Change the docs title                | Edit `SPECTACULAR_SETTINGS["TITLE"]` in `settings.py`         |
