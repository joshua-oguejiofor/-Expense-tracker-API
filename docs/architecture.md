# Architecture and Design Decisions

## Overview

One Django project (`config`) with one app (`expenses`). The app has three layers:

```
HTTP request
   │
   ▼
views.py          Thin: authentication, picking the right data, returning a response
   │
   ├─ serializers.py   Validate input, shape output
   ├─ filters.py       Turn query-string parameters into database filters
   ├─ reports.py       Calculations (totals, budgets, trend), no HTTP code in here
   ▼
models.py         Tables and rules enforced by the database
```

`reports.py` is plain Python that takes a user and a month. The JSON API and the HTML dashboard
both call it, so the two can never disagree, and it is easy to test without HTTP.

## Data model

```
User (Django's built-in)
  │ 1
  ├────────< Category   name (unique per user)
  │            │ 1                       │ 1
  │            ├────────< Expense        └────────< Budget
  │ 1          │          title, amount,            month (first day),
  ├────────< Expense      spent_on, note             limit
  └────────< Budget       (category is optional)
```

| Model      | Fields                                                                 | Database rules                                                            |
|------------|------------------------------------------------------------------------|---------------------------------------------------------------------------|
| `Category` | `owner`, `name`, `created_at`                                          | `(owner, name)` unique                                                    |
| `Expense`  | `owner`, `category` (optional), `title`, `amount`, `spent_on`, `note`, `created_at`, `updated_at` | `amount > 0` check; index on `(owner, spent_on)` |
| `Budget`   | `owner`, `category`, `month`, `limit`, `created_at`                    | `(owner, category, month)` unique; `limit > 0` check                      |

Notes:

- **Money uses `DecimalField`** (never floats), so 0.1 + 0.2 is exactly 0.3.
- **Rules live in the database as well as the serializers.** Serializers give friendly error
  messages, and constraints guarantee the data stays valid even if someone writes through
  the admin or a script.
- **Deleting a category** sets `Expense.category` to `NULL` (shown as "Uncategorized"), so
  history is never lost by tidying categories. It deletes that category's budgets, since a
  budget makes no sense without its category.
- **Every table has an `owner`.** The `(owner, spent_on)` index serves the most common query:
  "my expenses in a date range".

## Key design decisions

| Decision | Why |
|----------|-----|
| **Bearer-token authentication** (DRF's built-in tokens) | Simple and standard for scripts and mobile apps, with no extra packages. The API accepts **only** the token, never a cookie, so a malicious website cannot forge API requests and there is no CSRF to manage. The word `Bearer` also lets Swagger add the scheme for you, so you paste just the token. |
| **Owner filtering in one base class** (`OwnedModelViewSet`) | Data isolation is written once. A new endpoint cannot forget it. Foreign records return `404`, which does not reveal that they exist. |
| **Owner is set by the server** | `owner` is not a serializer field, so a client cannot create data for someone else. |
| **Category ids are validated per user** (`UserCategoryField`) | You cannot attach your expense to another user's category. |
| **`amount` and `limit` are strings in JSON** | Avoids floating-point rounding in clients. |
| **Budgets are stored on the first day of the month** | One budget per category per month is easy to enforce and to look up. Any day in the month is accepted on input. |
| **Reports use database aggregation** (`Sum`, `Count`, `TruncMonth`) | The database does the arithmetic in one query, not a Python loop over every expense. |
| **Trend fills in empty months** | Charts need a continuous series, so clients do not have to patch gaps. |
| **Dashboard is HTML and CSS only** | No JavaScript, no CDN, and no build step. It works offline, and the numbers it shows are the ones in the template, which makes it easy to test. |
| **SQLite by default, PostgreSQL by setting** | A reviewer can run the project with zero setup, while production use only needs environment variables. |
| **Settings from the environment** | No secrets in the repository. The app refuses to start without `SECRET_KEY` outside development. |
| **Swagger assets served locally** (`drf-spectacular-sidecar`) | `/docs/` works without internet access. |

## Request lifecycle example: `POST /api/v1/expenses/`

1. `BearerTokenAuthentication` reads the `Authorization: Bearer <token>` header and finds the user (else `401`).
2. `ExpenseViewSet.create` builds an `ExpenseSerializer`.
3. The serializer validates the fields. `UserCategoryField` checks the category belongs to the user.
4. `perform_create` saves the expense with `owner=request.user`.
5. The response is `201` with the saved expense.

## Testing approach

- **Models:** constraints are tested against the real database, to prove the rules hold even without the API.
- **API:** each endpoint is tested for the success path, validation errors, and authentication.
  Isolation between two users is tested everywhere data is read or written.
- **Reports:** month boundaries (first and last day), other users' data, empty months, and
  the budget maths, with the clock fixed so results never depend on the day the tests run.
- **Dashboard:** login redirect, rendered numbers, relative bar heights and data isolation.
- Tests run on an in-memory database with no network access.

The GitHub Actions workflow (`.github/workflows/tests.yml`) runs `check`, a migrations check,
OpenAPI schema validation and the test suite on every push.

## How to extend

- **New report:** add a function to `reports.py`, a serializer, and a small `APIView` in `views.py`.
- **New field on `Expense`:** add it to the model, run `python manage.py makemigrations`,
  add it to `ExpenseSerializer.Meta.fields`, and add a test.
- **Recurring expenses or currencies:** add a model with an `owner` foreign key and subclass `OwnedModelViewSet`.
  Isolation and pagination come with it.
- **Another database:** set `DB_ENGINE=postgres` and the `DB_*` variables.
