# Expense Tracker API

A Django REST backend for tracking personal expenses. Users sign up, record expenses
in their own categories, set monthly budgets, and get spending reports as JSON or as a
chart dashboard in the browser.

It needs **no external accounts or services**. It runs on SQLite out of the box, and every
test works offline.

## What it does

- **Models:** `Category`, `Expense` and `Budget`, each owned by a user.
- **REST API** (`/api/v1/`): token authentication, full CRUD, filtering, search, sorting and
  pagination, plus summary and trend reports.
- **Data visualization:** a dashboard at `/dashboard/` with a category breakdown, budget
  progress bars and a 6-month trend chart. It is plain HTML and CSS with no JavaScript libraries.
- **Interactive API docs:** Swagger UI at `/docs/` and ReDoc at `/redoc/`.
- **106 automated tests**, all passing.

## Quick start

Requires Python 3.11 or newer.

```bash
git clone <your-repository-url>
cd expense-tracker-api

python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                 # DEBUG=true is already set for local use
python manage.py migrate
python manage.py seed_demo_data      # optional: demo user with 6 months of expenses
python manage.py runserver
```

Then open:

| URL                                | What you get                                           |
|------------------------------------|--------------------------------------------------------|
| http://localhost:8000/dashboard/   | Charts. Log in as `demo` / `demo-pass-12345` (after `seed_demo_data`) |
| http://localhost:8000/docs/        | Swagger UI, where you can try every endpoint           |
| http://localhost:8000/redoc/       | Readable API reference                                 |
| http://localhost:8000/admin/       | Django admin (create an admin with `python manage.py createsuperuser`) |

### Try the API in 60 seconds

```bash
# 1. Create an account (returns a token)
curl -X POST http://localhost:8000/api/v1/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"username": "sam", "password": "a-Strong-pass-1"}'

# 2. Use the token on every request
TOKEN=<paste the token here>

curl -X POST http://localhost:8000/api/v1/categories/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "Food"}'

curl -X POST http://localhost:8000/api/v1/expenses/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title": "Groceries", "amount": "45.30", "category": 1, "spent_on": "2026-12-03"}'

curl -H "Authorization: Bearer $TOKEN" "http://localhost:8000/api/v1/reports/summary/?month=2026-12"
```

In Swagger UI: call **POST /auth/login/** (tap **Try it out**, then **Execute**), copy the token, click **Authorize**,
paste **only the token** (Swagger adds the word `Bearer` for you), and click **Authorize** again. The token is remembered
after a page refresh.

## Running the tests

```bash
python manage.py test            # run everything
python manage.py test -v 2       # list every test as it runs
python manage.py test expenses.tests.test_reports   # one module
```

No `.env` file, database server or internet connection is needed. Tests use an in-memory
database. See [Test coverage](#test-coverage) below.

## Project structure

```
expense-tracker-api/
├── config/                  Django project: settings, root URLs, WSGI/ASGI
├── expenses/                The application
│   ├── models.py                Category, Expense, Budget
│   ├── serializers.py           Validation and JSON shapes
│   ├── views.py                 API endpoints and the dashboard view
│   ├── urls.py                  API routes
│   ├── filters.py               Expense filters (category, dates, amounts)
│   ├── reports.py               Report calculations, shared by API and dashboard
│   ├── pagination.py            Page-number pagination
│   ├── admin.py                 Django admin setup
│   ├── templates/               Dashboard and login pages
│   ├── management/commands/seed_demo_data.py   Demo data generator
│   ├── migrations/
│   └── tests/                   106 tests
├── docs/
│   ├── api.md                   Every endpoint with request/response examples
│   ├── architecture.md          Data model, design decisions, how to extend
│   ├── how-api-docs-work.md     How the Swagger docs are generated (drf-spectacular)
│   └── authentication.md        Tokens, the Authorize button and login, explained
├── Dockerfile, docker-compose.yml
├── .github/workflows/tests.yml  Runs the checks and tests on every push
├── .env.example
└── requirements.txt
```

## Documentation

- [docs/api.md](docs/api.md): the full API reference with curl examples
- [docs/architecture.md](docs/architecture.md): data model, design decisions and trade-offs
- [docs/how-api-docs-work.md](docs/how-api-docs-work.md): how the automatic Swagger docs are generated
- [docs/authentication.md](docs/authentication.md): tokens, the Authorize button and login, explained

## Configuration

Settings come from environment variables, or from a `.env` file. See `.env.example`.

| Variable         | Default                 | Meaning                                                      |
|------------------|-------------------------|--------------------------------------------------------------|
| `DEBUG`          | `false`                 | Development mode. Set `true` locally.                        |
| `SECRET_KEY`     | none                    | Required when `DEBUG=false`. Use a long random string.       |
| `ALLOWED_HOSTS`  | `localhost,127.0.0.1`   | Comma-separated hostnames.                                   |
| `TIME_ZONE`      | `UTC`                   | Decides which day counts as "today" and "this month".        |
| `DB_ENGINE`      | `sqlite`                | `sqlite` or `postgres`.                                      |
| `SQLITE_NAME`    | `db.sqlite3`            | SQLite file name.                                            |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | none | PostgreSQL connection, used when `DB_ENGINE=postgres`. |
| `SECURE_COOKIES` | `false`                 | Set `true` behind HTTPS.                                     |
| `CSRF_TRUSTED_ORIGINS` | none             | Comma-separated origins allowed to submit forms (needed behind a proxy or on another domain). |
| `LOG_LEVEL`      | `INFO`                  | Python log level.                                            |

To use PostgreSQL, run `pip install "psycopg[binary]"`, then set `DB_ENGINE=postgres` and the
`DB_*` values.

## Docker

```bash
SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(50))") docker compose up --build
```

Then open http://localhost:8000/docs/. Migrations run on start, and the SQLite file is kept
in a Docker volume. To load demo data:
`docker compose exec web python manage.py seed_demo_data`.

## Security notes

- Passwords are hashed and checked against Django's password validators.
- Every query is filtered by the logged-in user. Another user's record returns `404`, as if
  it did not exist, and you cannot attach your expense to someone else's category.
- `SECRET_KEY` must be set outside development, because the app refuses to start without it.
- The API accepts only the token (`Authorization: Bearer <token>`). Cookies are never accepted by the API. The browser pages use Django sessions with
  CSRF protection.

## Test coverage

| Test module                  | Tests | Covers                                                                          |
|------------------------------|------:|---------------------------------------------------------------------------------|
| `test_models.py`             |    12 | Constraints (unique names, positive amounts), delete behaviour, ordering        |
| `test_auth_api.py`           |    22 | Register, login, bearer tokens, cookies ignored, Swagger padlocks, public docs |
| `test_expense_api.py`        |    24 | CRUD, validation, owner isolation, filters, search, sorting, pagination         |
| `test_category_budget_api.py`|    17 | Category and budget rules, month normalisation, duplicates, isolation           |
| `test_reports.py`            |    15 | Totals, percentages, budget status, month boundaries, trend zero-filling        |
| `test_dashboard.py`          |    11 | Login redirect, numbers shown, chart heights, navigation, data isolation        |
| `test_seed_command.py`       |     5 | Demo data creation, idempotency, `--reset`                                      |
| **Total**                    | **106**|                                                                                 |
