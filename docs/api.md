# API Reference

Base URL: `http://localhost:8000/api/v1/`

Interactive version: <http://localhost:8000/docs/> (Swagger UI) and <http://localhost:8000/redoc/>.
Machine-readable schema: `/api/schema/`.

## Conventions

- Requests and responses are JSON. Send `Content-Type: application/json`.
- **Authentication:** every endpoint except `auth/*` and `health/` needs the header
  `Authorization: Bearer <token>`. Get a token from `auth/register/` or `auth/login/`. Cookies are never accepted by the API.
- **Money** is a string with two decimals (`"45.30"`), so no precision is lost.
- **Dates** are `YYYY-MM-DD`. **Months** in report URLs are `YYYY-MM`.
- **Ownership:** you only ever see your own data. Another user's record returns `404`.
- **Pagination** applies to list endpoints: `?page=2&page_size=50` (default 20, max 100).
  Lists return `{"count": 25, "next": "...", "previous": null, "results": [...]}`.
- **Errors:** field errors look like `{"amount": ["A valid number is required."]}` and other
  errors like `{"detail": "Not found."}`.

| Status | Meaning                                                  |
|-------:|----------------------------------------------------------|
| 200    | OK                                                       |
| 201    | Created                                                  |
| 204    | Deleted, no body                                         |
| 400    | Invalid input (the body lists the problems)              |
| 401    | Missing or invalid token                                 |
| 404    | Not found, or it belongs to someone else                 |
| 415    | The body was not JSON                                    |

## Endpoint summary

| Method              | Path                      | Purpose                                     |
|---------------------|---------------------------|---------------------------------------------|
| POST                | `/auth/register/`         | Create an account, get a token              |
| POST                | `/auth/login/`            | Get a token for an existing account         |
| GET, POST           | `/categories/`            | List or create categories                   |
| GET, PUT, PATCH, DELETE | `/categories/{id}/`   | Read, change or delete one category         |
| GET, POST           | `/expenses/`              | List (filter, search, sort) or create       |
| GET, PUT, PATCH, DELETE | `/expenses/{id}/`     | Read, change or delete one expense          |
| GET, POST           | `/budgets/`               | List or create monthly budgets              |
| GET, PUT, PATCH, DELETE | `/budgets/{id}/`      | Read, change or delete one budget           |
| GET                 | `/reports/summary/`       | Spending summary for one month              |
| GET                 | `/reports/trend/`         | Total spending per month                    |
| GET                 | `/health/`                | Service and database check (no token)       |

---

## Authentication

### `POST /auth/register/`

| Field      | Type   | Required | Notes                                                   |
|------------|--------|----------|---------------------------------------------------------|
| `username` | string | yes      | Unique, case-insensitive                                |
| `password` | string | yes      | Checked against Django's validators (length, common passwords, similarity to username) |
| `email`    | string | no       |                                                         |

```bash
curl -X POST http://localhost:8000/api/v1/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"username": "sam", "password": "a-Strong-pass-1"}'
```

`201 Created`

```json
{"username": "sam", "token": "9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b"}
```

`400` if the username is taken or the password is weak:
`{"password": ["This password is too common."]}`.

### `POST /auth/login/`

```bash
curl -X POST http://localhost:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "sam", "password": "a-Strong-pass-1"}'
```

`200 OK`: `{"token": "9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b"}`.
`400` for wrong credentials. Login accepts **JSON only**; a form body gets `415`.
Any `Authorization` header you send is ignored here, so an old token never blocks a login.

---

## Categories

Fields: `id`, `name` (max 50 chars, unique per user ignoring case), `created_at`.

```bash
curl -X POST http://localhost:8000/api/v1/categories/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "Food"}'
```

`201 Created`

```json
{"id": 1, "name": "Food", "created_at": "2026-12-08T10:15:30.123456Z"}
```

List supports `?search=foo` and `?ordering=name` (or `created_at`, with `-` for descending).

Deleting a category does **not** delete its expenses. They become uncategorized.

---

## Expenses

| Field           | Type    | Required | Notes                                              |
|-----------------|---------|----------|----------------------------------------------------|
| `id`            | integer | read-only|                                                    |
| `title`         | string  | yes      | Max 120 chars                                      |
| `amount`        | decimal | yes      | Greater than 0, up to 8 digits and 2 decimals      |
| `category`      | integer | no       | Id of one of **your** categories, or `null`        |
| `category_name` | string  | read-only| `null` when uncategorized                          |
| `spent_on`      | date    | no       | Defaults to today                                  |
| `note`          | string  | no       |                                                    |
| `created_at`, `updated_at` | datetime | read-only |                                      |

```bash
curl -X POST http://localhost:8000/api/v1/expenses/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title": "Groceries", "amount": "45.30", "category": 1, "spent_on": "2026-12-03"}'
```

`201 Created`

```json
{
  "id": 7,
  "title": "Groceries",
  "amount": "45.30",
  "category": 1,
  "category_name": "Food",
  "spent_on": "2026-12-03",
  "note": "",
  "created_at": "2026-12-08T10:20:00.000000Z",
  "updated_at": "2026-12-08T10:20:00.000000Z"
}
```

### Listing, filtering, searching and sorting

`GET /expenses/` accepts these query parameters, and you can combine them:

| Parameter                   | Example                | Effect                                        |
|-----------------------------|------------------------|-----------------------------------------------|
| `category`                  | `?category=1`          | Only this category                            |
| `date_from`, `date_to`      | `?date_from=2026-12-01&date_to=2026-12-31` | Inclusive date range     |
| `min_amount`, `max_amount`  | `?min_amount=10&max_amount=100` | Inclusive amount range              |
| `search`                    | `?search=coffee`       | Matches title or note                         |
| `ordering`                  | `?ordering=-amount`    | `spent_on`, `amount` or `created_at`; `-` reverses. Default: newest first |
| `page`, `page_size`         | `?page=2&page_size=50` | Pagination                                    |

```bash
curl -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/api/v1/expenses/?category=1&min_amount=10&ordering=-amount"
```

An invalid filter value (for example `date_from=banana`) returns `400`.

### Changing and deleting

- `PATCH /expenses/{id}/` changes only the fields you send.
- `PUT /expenses/{id}/` replaces the expense (`title` and `amount` are required).
- `DELETE /expenses/{id}/` returns `204`.

---

## Budgets

A budget is a spending limit for one category in one month.

| Field           | Type    | Notes                                                              |
|-----------------|---------|--------------------------------------------------------------------|
| `category`      | integer | Id of one of your categories                                       |
| `category_name` | string  | read-only                                                          |
| `month`         | date    | Any day in the month. It is stored as the first day of that month. |
| `limit`         | decimal | Greater than 0                                                     |

```bash
curl -X POST http://localhost:8000/api/v1/budgets/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"category": 1, "month": "2026-12-17", "limit": "400.00"}'
```

`201 Created`

```json
{"id": 1, "category": 1, "category_name": "Food", "month": "2026-12-01",
 "limit": "400.00", "created_at": "2026-12-08T10:25:00.000000Z"}
```

`400` if a budget for that category and month already exists.

---

## Reports

### `GET /reports/summary/?month=YYYY-MM`

Spending for one month. `month` defaults to the current month; a malformed value returns `400`.

```bash
curl -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/api/v1/reports/summary/?month=2026-12"
```

```json
{
  "month": "2026-12",
  "total": "200.00",
  "expense_count": 4,
  "by_category": [
    {"category_id": 1, "category": "Food", "total": "100.00", "count": 2, "percentage": 50.0},
    {"category_id": null, "category": "Uncategorized", "total": "70.00", "count": 1, "percentage": 35.0},
    {"category_id": 2, "category": "Fun", "total": "30.00", "count": 1, "percentage": 15.0}
  ],
  "budgets": [
    {"category_id": 1, "category": "Food", "limit": "80.00", "spent": "100.00",
     "remaining": "-20.00", "percent_used": 125.0, "over_budget": true}
  ]
}
```

`by_category` is sorted biggest first. `remaining` is negative when you are over budget.

### `GET /reports/trend/?months=6`

Total spending for each of the last N months (1 to 24, default 6), ending with the current
month. Months without expenses appear with `"0.00"`, so the series has no gaps.

```json
[
  {"month": "2026-07", "total": "525.10"},
  {"month": "2026-08", "total": "0.00"},
  {"month": "2026-09", "total": "807.45"}
]
```

---

## Health check

### `GET /health/`

No token needed. Runs a query against the database.

- `200`: `{"status": "ok"}`
- `503`: `{"status": "error"}` when the database cannot be reached.

---

## Dashboard (browser)

`GET /dashboard/?month=YYYY-MM` is an HTML page, not JSON. It uses the same report functions
as the API, so the numbers always match. Log in at `/accounts/login/` with the same username
and password you registered with. An invalid `month` falls back to the current month.
