# Architecture

This page explains how the code is organised and why a few decisions were made the way they were.

## The pieces

```
Browser (dashboard)  ──►  DashboardView ──┐
                                           ├──►  reports.py  ──►  models  ──►  database
API client / Swagger ──►  DRF views ───────┘
                              │
                              └──►  serializers.py (validation, JSON shapes)
```

There is one app, `expenses`, and one project package, `config`. The app is small enough that splitting it further would only add files.

| File | Responsibility |
|---|---|
| `models.py` | Tables and database constraints |
| `serializers.py` | Turns JSON into validated data and back. Holds the validation rules |
| `views.py` | Connects URLs to serializers and models. Contains the API views and the dashboard view |
| `reports.py` | The summary and trend queries |
| `filters.py` | Query-string filters for the expense list |
| `pagination.py` | Page size rules |
| `authentication.py` | Bearer token authentication |
| `urls.py` | API routes. `config/urls.py` has the dashboard, admin and docs routes |

## Data model

```
User ──< Category ──< Expense
  │          │
  │          └──< Budget
  ├──────────────< Expense
  └──────────────< Budget
```

Every row has an `owner`. Deleting a user deletes everything they own.

**Category**: `name`. Unique together with `owner`.

**Expense**: `title`, `amount`, `spent_on`, `note`, optional `category`, timestamps. When a category is deleted its expenses stay and the category becomes null (`SET_NULL`). People do not expect their history to disappear because they tidied up their categories.

**Budget**: `category`, `month` (always the first day), `limit`. Unique together with owner, category and month. A budget only makes sense with its category, so it is deleted with it (`CASCADE`).

Rules that must always hold are enforced in the database as well as in the serializers:

- `Expense.amount > 0` (check constraint)
- `Budget.limit > 0` (check constraint)
- one category name per owner, one budget per owner, category and month (unique constraints)
- an index on `(owner, spent_on)`, since almost every query filters by user and date

The serializers check the same things first so that the client gets a readable message instead of a database error. The category name check also ignores case, which the database constraint does not.

## One place for ownership

`OwnedModelViewSet` is the base class for the three viewsets. It filters `get_queryset()` by `owner=request.user` and sets the owner in `perform_create()`. Because every lookup, update and delete goes through `get_queryset()`, another user's object is simply not found (404). A view cannot forget to check, because there is nothing to remember.

The serializers have a matching rule. `UserCategoryField` only accepts category ids that belong to the current user, so you cannot attach your expense to someone else's category.

## Reports

`reports.py` does the arithmetic with `Sum`, `Count` and `TruncMonth` in the database, not in Python loops. Both the JSON endpoints and the dashboard call the same functions, so the numbers on the dashboard always match the API.

- `monthly_summary(user, month_start)` returns the total, the per-category breakdown and the status of each budget.
- `monthly_trend(user, months)` fills in months with no expenses as zero. A chart needs a continuous series, and doing the filling on the server means every client does not have to.
- `add_months()` does the month arithmetic with plain integers, so it works across year ends.
- Totals are `Decimal` all the way through and are passed through serializers so they are written as strings (`"13.00"`) and not floats.

## Dashboard

`/dashboard/` is a normal Django template view behind `LoginRequiredMixin`. It uses session login, the same as the admin site. The bars are `div` elements with a percentage height or width calculated in the view, so there is no JavaScript at all and nothing to download. Dark mode follows the browser setting through CSS variables.

The dashboard is read only. It exists to show the reports visually. Creating and editing data is done through the API.

## Authentication in one paragraph

The API accepts only a token in the `Authorization` header. The dashboard and the admin use the Django session cookie. The two are kept separate on purpose: cookies are sent by the browser automatically, which is what makes CSRF attacks possible, so an API that ignored the difference would need CSRF handling on every endpoint. Details are in [authentication.md](authentication.md).

## Settings and environments

`config/settings.py` reads everything from environment variables. A few choices worth knowing:

- `SECRET_KEY` has no default in production. The app raises an error at start if it is missing and `DEBUG` is off.
- With `DEBUG` off the app sets `X-Frame-Options: DENY`, disables content sniffing and, if `SECURE_COOKIES=true`, marks the session and CSRF cookies as secure.
- SQLite is the default so the project runs after a `pip install`. `DB_ENGINE=postgres` switches to PostgreSQL, which is what `docker-compose.yml` uses.
- During tests the password hasher is swapped for a fast one. It is never active outside the test run.

## Docker

The `Dockerfile` installs the requirements, runs `collectstatic` and starts gunicorn as an unprivileged user. The container runs `migrate` before starting the server. `docker-compose.yml` adds a PostgreSQL container with a health check, and the app container waits for it to be healthy. The database port is not published to the host.

## Testing approach

Tests use Django's test runner and DRF's `APIClient`. Each file covers one area (see the README). Two things get most of the attention because they are easy to get wrong: users must never see each other's data, and the reports must give the right numbers (including month boundaries). Report tests pin "today" with a mock so they do not depend on the date they are run.

## Possible next steps

- Throttling on the login endpoint
- Tokens that expire, or JWT
- Recurring expenses
- CSV export
