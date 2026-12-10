# API Reference

Base path: `/api/v1/`. Requests and responses are JSON. All examples below were produced by the running application.

An interactive version of this page is at `/docs/` (Swagger UI) and `/redoc/`. The raw OpenAPI schema is at `/api/schema/`.

## Conventions

**Authentication.** Send `Authorization: Bearer <token>` on every request except register, login and health. See [authentication.md](authentication.md).

**Money** is a decimal string with two places (`"12.50"`), never a float. The same applies to report totals.

**Dates.** `spent_on` is `YYYY-MM-DD`. Months are `YYYY-MM` in query strings. Timestamps are ISO 8601 in UTC.

**Pagination.** List endpoints return:

```json
{
  "count": 42,
  "next": "http://localhost:8000/api/v1/expenses/?page=2",
  "previous": null,
  "results": [ ... ]
}
```

20 items per page by default. `?page_size=50` changes it (maximum 100). A page that does not exist returns `404 {"detail": "Invalid page."}`.

**Ownership.** Every query is limited to the logged-in user. Another user's object gives `404`, as if it did not exist. Pointing an expense or budget at another user's category gives `400` on the `category` field.

**Errors.** Validation errors are `400` with the field names as keys:

```json
{"amount": ["Ensure this value is greater than or equal to 0.01."]}
```

Errors that belong to the whole object use `non_field_errors`.

| Status | Meaning |
|---|---|
| 200, 201, 204 | Success, created, deleted |
| 400 | Invalid input |
| 401 | Missing or invalid token |
| 404 | Not found, or belongs to someone else |
| 405 | Method not allowed (for example PATCH on a category) |
| 415 | Request body was not JSON |

## Auth

### POST /auth/register/

Creates a user and returns the token. No token needed.

```json
{"username": "sam", "password": "a-Strong-pass-1", "email": "sam@example.com"}
```

`email` is optional. Response `201`:

```json
{"username": "sam", "token": "a9225242ecd1f989ca46148db52550fdb218db4b"}
```

Errors (`400`): username taken (checked ignoring case), or a password that fails Django's validators (too short, too common, all digits, too similar to the username).

```json
{"password": ["This password is too short. It must contain at least 8 characters.", "This password is too common."]}
```

### POST /auth/login/

```json
{"username": "sam", "password": "a-Strong-pass-1"}
```

Response `200`:

```json
{"token": "a9225242ecd1f989ca46148db52550fdb218db4b"}
```

It is the same token every time. A wrong password gives `400 {"non_field_errors": ["Unable to log in with provided credentials."]}`. The body must be JSON, a form body gives `415`. This endpoint ignores any `Authorization` header and any cookies.

## Categories

A category groups expenses ("Food", "Transport"). Names are unique per user, ignoring case. Surrounding spaces are trimmed.

| Method | Path | Notes |
|---|---|---|
| GET | `/categories/` | Supports `?search=` and `?ordering=name` or `created_at` (prefix `-` to reverse) |
| POST | `/categories/` | |
| GET | `/categories/{id}/` | |
| PUT | `/categories/{id}/` | Replaces the category, so `name` is required |
| DELETE | `/categories/{id}/` | `204`. Its expenses are kept and become uncategorized. Its budgets are deleted. |

PATCH is switched off for categories because the only editable field is `name`.

```json
{"name": "Food"}
```

```json
{"id": 1, "name": "Food", "created_at": "2026-12-10T01:16:50.659498Z"}
```

## Expenses

| Method | Path | Notes |
|---|---|---|
| GET | `/expenses/` | Filter, search, sort, paginate (below) |
| POST | `/expenses/` | |
| GET | `/expenses/{id}/` | |
| PUT | `/expenses/{id}/` | Replace. `title` and `amount` are required |
| PATCH | `/expenses/{id}/` | Change only the fields you send |
| DELETE | `/expenses/{id}/` | `204` |

Fields:

| Field | Type | Notes |
|---|---|---|
| `id` | integer | read only |
| `title` | string, max 120 | required |
| `amount` | decimal | required, at least 0.01, two decimal places |
| `category` | integer or null | optional, must be one of your categories |
| `category_name` | string or null | read only |
| `spent_on` | date | optional, defaults to today |
| `note` | string | optional |
| `created_at`, `updated_at` | timestamp | read only |

Create:

```json
{"title": "Lunch", "amount": "12.50", "category": 1, "spent_on": "2026-12-02"}
```

Response `201`:

```json
{
  "id": 1,
  "title": "Lunch",
  "amount": "12.50",
  "category": 1,
  "category_name": "Food",
  "spent_on": "2026-12-02",
  "note": "",
  "created_at": "2026-12-10T01:16:50.675121Z",
  "updated_at": "2026-12-10T01:16:50.675136Z"
}
```

An owner cannot be sent in the body. It is always the logged-in user.

### Filtering, search and sorting

All of these can be combined.

| Parameter | Example | Meaning |
|---|---|---|
| `category` | `category=3` | Category id |
| `date_from` | `date_from=2026-12-01` | On or after this date |
| `date_to` | `date_to=2026-12-31` | On or before this date |
| `min_amount` | `min_amount=10` | At least this amount |
| `max_amount` | `max_amount=100` | At most this amount |
| `search` | `search=coffee` | Matches `title` or `note`, ignoring case |
| `ordering` | `ordering=-amount` | `spent_on`, `amount` or `created_at`. `-` reverses. The default is newest `spent_on` first |

```
GET /api/v1/expenses/?category=1&date_from=2026-12-01&min_amount=5&ordering=-amount
```

An invalid value, such as `date_from=banana`, returns `400`.

## Budgets

A budget is a spending limit for one category in one month.

| Method | Path | Notes |
|---|---|---|
| GET | `/budgets/` | `?ordering=month` or `limit` |
| POST | `/budgets/` | |
| GET | `/budgets/{id}/` | |
| PUT | `/budgets/{id}/` | Replace |
| PATCH | `/budgets/{id}/` | Change only the fields you send |
| DELETE | `/budgets/{id}/` | `204` |

```json
{"category": 1, "month": "2026-12-15", "limit": "200.00"}
```

Any date in the month works. It is stored as the first day, so the response shows `"month": "2026-12-01"`.

```json
{"id": 1, "category": 1, "category_name": "Food", "month": "2026-12-01", "limit": "200.00", "created_at": "2026-12-10T01:16:50.696830Z"}
```

`limit` must be above zero. A second budget for the same category and month gives `400 {"non_field_errors": ["A budget for this category and month already exists."]}`.

## Reports

### GET /reports/summary/

Optional `?month=YYYY-MM`, defaults to the current month. An invalid month gives `400`.

```json
{
  "month": "2026-12",
  "total": "13.00",
  "expense_count": 1,
  "by_category": [
    {"category_id": 1, "category": "Food", "total": "13.00", "count": 1, "percentage": 100.0}
  ],
  "budgets": [
    {
      "category_id": 1, "category": "Food",
      "limit": "250.00", "spent": "13.00", "remaining": "237.00",
      "percent_used": 5.2, "over_budget": false
    }
  ]
}
```

`by_category` is sorted with the biggest total first. Expenses without a category appear as `"Uncategorized"` with `category_id` null. `budgets` lists the budgets of that month, with how much was spent against each.

### GET /reports/trend/

Optional `?months=N` (1 to 24, default 6). Returns one entry per month, ending with the current month. Months without expenses are included with `"0.00"`, so the list is always continuous.

```json
[
  {"month": "2026-10", "total": "0.00"},
  {"month": "2026-11", "total": "0.00"},
  {"month": "2026-12", "total": "13.00"}
]
```

## Health

### GET /health/

No token needed. Runs `SELECT 1` against the database.

```json
{"status": "ok"}
```

If the database cannot be reached the response is `503 {"status": "error"}`.
