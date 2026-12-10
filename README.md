# Expense Tracker API

A Django REST API for tracking personal expenses. Users register, record expenses under their own categories, set a monthly budget per category and get spending reports. A small browser dashboard shows the same reports as charts.

Each user only ever sees their own data. Authentication is by token for the API and by session for the dashboard.

## What it does

- Register and log in, receive an API token
- Create categories, expenses and monthly budgets (full CRUD)
- Filter, search, sort and paginate the expense list
- Monthly summary report: total, breakdown by category, budget status
- Spending trend for the last N months
- Dashboard at `/dashboard/` with bar charts built from plain HTML and CSS (no JavaScript libraries)
- Swagger UI and ReDoc generated from the code
- Health check endpoint
- A management command that fills the database with demo data
- 106 automated tests

## Stack

- Python 3.12, Django 5.2, Django REST Framework 3.18
- drf-spectacular for the OpenAPI schema and Swagger UI (assets are served locally by `drf-spectacular-sidecar`)
- django-filter for the expense filters
- SQLite by default, PostgreSQL through an environment variable
- WhiteNoise for static files, gunicorn in Docker

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # Windows: copy .env.example .env
python manage.py migrate
python manage.py seed_demo_data    # optional, see below
python manage.py runserver
```

Then open:

| URL | What |
|---|---|
| http://localhost:8000/docs/ | Swagger UI |
| http://localhost:8000/redoc/ | ReDoc |
| http://localhost:8000/dashboard/ | Dashboard (asks you to log in) |
| http://localhost:8000/admin/ | Django admin (needs `python manage.py createsuperuser`) |

`.env.example` sets `DEBUG=true` and uses SQLite, so nothing else has to be configured.

### Demo data

`python manage.py seed_demo_data` creates a user `demo` with password `demo-pass-12345`, five categories, six months of expenses and budgets for the current month. Log in with that user on the dashboard or through the API. Run it with `--reset` to throw the demo data away and create it again. The data is seeded with a fixed random seed, so it is the same each time.

## Run it with Docker and PostgreSQL

`docker-compose.yml` starts two containers: PostgreSQL 17 and the app (gunicorn). The database port is not published to your machine, so it will not collide with a PostgreSQL server you already run on 5432.

Compose reads a `.env` file in the project folder. These variables are required, compose stops with a message if one is missing:

```
SECRET_KEY=put-a-long-random-string-here
ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=expense_tracker
DB_USER=expense_user
DB_PASSWORD=choose-a-password
DB_PORT=5432
```

Then:

```bash
docker compose up --build
```

The app is on **http://localhost:8001/docs/** (container port 8000 is mapped to 8001). Migrations run when the container starts. To add demo data or an admin user:

```bash
docker compose exec web python manage.py seed_demo_data
docker compose exec web python manage.py createsuperuser
```

`docker compose down` stops everything and keeps the data. Add `-v` to delete the database volume as well.

## Using the API

Every endpoint is under `/api/v1/`. The full reference is in [docs/api.md](docs/api.md). A short walk-through with curl:

```bash
# 1. Register. The response contains your token.
curl -X POST http://localhost:8000/api/v1/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"username": "sam", "password": "a-Strong-pass-1"}'

# 2. Send the token on every other request
TOKEN=paste-the-token-here

curl -X POST http://localhost:8000/api/v1/categories/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "Food"}'

curl -X POST http://localhost:8000/api/v1/expenses/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title": "Lunch", "amount": "12.50", "category": 1, "spent_on": "2026-12-02"}'

curl "http://localhost:8000/api/v1/expenses/?date_from=2026-12-01&ordering=-amount" \
  -H "Authorization: Bearer $TOKEN"

curl "http://localhost:8000/api/v1/reports/summary/?month=2026-12" \
  -H "Authorization: Bearer $TOKEN"
```

In Swagger UI: call `register` or `login`, copy the token from the response, press **Authorize**, paste the token (only the token, Swagger adds the word `Bearer`) and every other endpoint will work. See [docs/authentication.md](docs/authentication.md).

### Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/auth/register/` | Create an account, returns a token |
| POST | `/auth/login/` | Returns the user's token |
| GET, POST | `/categories/` | List, create |
| GET, PUT, DELETE | `/categories/{id}/` | Read, replace, delete |
| GET, POST | `/expenses/` | List (filter, search, sort, paginate), create |
| GET, PUT, PATCH, DELETE | `/expenses/{id}/` | Read, replace, edit, delete |
| GET, POST | `/budgets/` | List, create |
| GET, PUT, PATCH, DELETE | `/budgets/{id}/` | Read, replace, edit, delete |
| GET | `/reports/summary/?month=YYYY-MM` | Totals for one month |
| GET | `/reports/trend/?months=6` | Total per month |
| GET | `/health/` | Service and database check |

Everything except register, login and health requires the token.

## Tests

```bash
python manage.py test
```

106 tests, about a second to run. They use a temporary database and need no `.env` file.

| File | Tests | Covers |
|---|---:|---|
| `test_auth_api.py` | 22 | Register, login, bearer token rules, cookies being ignored, docs authentication |
| `test_category_budget_api.py` | 17 | Category and budget CRUD, validation, isolation between users |
| `test_expense_api.py` | 24 | Expense CRUD, filters, search, ordering, pagination, isolation |
| `test_reports.py` | 15 | Summary and trend numbers, budget status, month validation |
| `test_dashboard.py` | 11 | Dashboard login, month navigation, chart values |
| `test_models.py` | 12 | Constraints, string output, delete behaviour |
| `test_seed_command.py` | 5 | The demo data command |

## Settings

Everything that changes between machines is read from environment variables (or a `.env` file in the project folder). Real environment variables win over the file.

| Variable | Default | Meaning |
|---|---|---|
| `DEBUG` | `false` | Turn on for development only |
| `SECRET_KEY` | none | Required unless `DEBUG=true`. The app refuses to start without it |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated host names |
| `CSRF_TRUSTED_ORIGINS` | empty | Needed for dashboard and admin forms behind a proxy or on another domain |
| `SECURE_COOKIES` | `false` | Set `true` when serving over HTTPS. Only read when `DEBUG=false` |
| `TIME_ZONE` | `UTC` | Decides what "this month" means |
| `LOG_LEVEL` | `INFO` | |
| `DB_ENGINE` | `sqlite` | `sqlite` or `postgres` |
| `SQLITE_NAME` | `db.sqlite3` | SQLite file name |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | `expense_tracker`, `postgres`, empty, `localhost`, `5432` | Used when `DB_ENGINE=postgres` |

To use PostgreSQL without Docker, set `DB_ENGINE=postgres` and the `DB_*` values in `.env`. The driver (`psycopg`) is already in `requirements.txt`.

## Project layout

```
config/                 project settings and root URLs
expenses/
  models.py             Category, Expense, Budget
  serializers.py        validation and JSON shapes
  views.py              API views and the dashboard view
  urls.py               API routes
  reports.py            summary and trend queries (shared by API and dashboard)
  filters.py            expense list filters
  pagination.py         page size rules
  authentication.py     bearer token authentication and its Swagger description
  admin.py              admin registrations
  templates/            dashboard and login page
  management/commands/  seed_demo_data
  tests/
docs/                   extra documentation
Dockerfile
docker-compose.yml
```

## More documentation

- [docs/api.md](docs/api.md): every endpoint with request and response examples
- [docs/architecture.md](docs/architecture.md): how the code is organised and why
- [docs/authentication.md](docs/authentication.md): tokens, sessions and cookies
- [docs/how-api-docs-work.md](docs/how-api-docs-work.md): how Swagger is generated from the code
