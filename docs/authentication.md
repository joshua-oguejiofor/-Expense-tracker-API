# Authentication Explained

This chapter explains how a user proves who they are: the **API token**, the **Authorize**
button in Swagger, what the **cookies** are for, and the settings behind them.

## The short version

1. The docs page (`/docs/`) is **public**. You do not need a token to open it.
2. To use the API you need a **token**. You get one by calling **register** or **login**. Those two need no token.
3. Every other endpoint needs the token in the header `Authorization: Bearer <token>`.
4. In Swagger, click **Authorize** and paste **only the token**. Swagger adds the word `Bearer` for you.
5. The API **never accepts cookies**. Cookies belong to the dashboard and the admin site only.

## An everyday picture: a hotel

| In a hotel                        | In this API                                     |
|-----------------------------------|-------------------------------------------------|
| Reception desk                    | `POST /auth/register/` and `POST /auth/login/`  |
| Key card handed to you            | The **token** (40 characters)                   |
| Tapping the card on your door     | Sending the header `Authorization: Bearer <token>` |
| The door only opens your own room | You only see your own expenses                  |
| Noticeboard in the lobby          | The `/docs/` page (anyone may read it)          |

## Three different "logins" in this project

They are separate on purpose, because they serve different kinds of users.

| Where                  | Used by                             | How you sign in                                                | What it gives you          |
|------------------------|-------------------------------------|----------------------------------------------------------------|----------------------------|
| **API token**          | curl, Swagger, mobile apps, scripts | `POST /api/v1/auth/register/` or `/auth/login/`, then send the header | Access to `/api/v1/...` |
| **Browser session**    | People using the dashboard          | The form at `/accounts/login/`                                 | The page `/dashboard/`     |
| **Django admin**       | The site owner                      | The form at `/admin/login/` (needs a superuser)                | The admin site             |

The same username and password work for the first two. Registering through the API creates a
normal user, who can then open the dashboard. Signing in at the dashboard does **not** let you
call the API, and having a token does **not** sign you in to the dashboard.

## Step by step: using the API in Swagger UI

### Step 1. Open the docs

Go to `http://localhost:8000/docs/`. No login is needed.

### Step 2. Create an account

Open **auth**, then **POST /api/v1/auth/register/**. Tap **Try it out**. Edit the example in
the box, then tap **Execute**:

```json
{"username": "sam", "password": "a-Strong-pass-1"}
```

The response (code `201`) contains your token:

```json
{"username": "sam", "token": "9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b"}
```

### Step 3. Log in (any time later)

Open **POST /api/v1/auth/login/**, tap **Try it out**, put your username and password in the
**Edit Value** box, then tap **Execute**. The box takes JSON, the same as register:

```json
{"username": "sam", "password": "a-Strong-pass-1"}
```

You get `200` and your token. It is the **same token** every time you log in.

### Step 4. Press Authorize

Tap the green **Authorize** button near the top of the page. The box has **one entry**:
`bearerAuth (http, Bearer)`.

- **Paste only the token** (the 40 characters). Do **not** type the word `Bearer`. Swagger adds it.
- Tap **Authorize**, then **Close**. The padlocks on the endpoints now look locked.

> **Good to know:** the token is remembered after you refresh the page. To forget it, open
> **Authorize** again and tap **Logout**.

### Step 5. Try a protected endpoint

Open **GET /api/v1/expenses/**, tap **Try it out**, then **Execute**. You should get `200`.
Swagger sent the header `Authorization: Bearer <your token>` for you.

## What happens behind the scenes

```
1. You send:       GET /api/v1/expenses/
                   Authorization: Bearer 9944b091...

2. Server reads the header and takes the token after the word "Bearer"

3. Server looks the token up in its table (authtoken_token)
        found     → this token belongs to user "sam"
        not found → 401 "Invalid token."

4. Django sets request.user = sam

5. The view only returns rows where owner = sam

6. You get sam's expenses, and nobody else's
```

## How the token is generated and stored

The token is created by the server, never by you.

```
POST /auth/register/
   1. Validate the username and password
   2. Create the user          (the password is hashed, never stored as text)
   3. Create the user's token  ← Token.objects.get_or_create(user=user)
   4. Return {"username": ..., "token": ...}
```

| Question | Answer |
|---|---|
| **Who makes it?** | Django REST Framework's `Token` model, called from `RegisterView` in `expenses/views.py`. |
| **How is it random?** | `secrets.token_hex(20)`: 20 random bytes from the operating system's secure random source, written as **40 hex characters** (0-9, a-f). It is not built from the username or password, so it cannot be worked out from them. |
| **Where is it stored?** | In the database table `authtoken_token` with three columns: `key` (the token itself), `user` (one user per token) and `created`. |
| **How many per user?** | One. `get_or_create` means a second call returns the existing token. |
| **How do I get it again?** | `POST /auth/login/` with username and password. It returns the same token. |
| **Does it expire?** | No. It stays valid until it is deleted. |
| **How is it revoked?** | Delete it in `/admin/` under **Tokens**. The user gets a fresh one at the next login. |
| **What creates the table?** | `"rest_framework.authtoken"` in `INSTALLED_APPS`, plus `python manage.py migrate`. |

### Where the word "Bearer" comes from

DRF's normal token check expects the word `Token`. This project changes that one word to
`Bearer` in `expenses/authentication.py`:

```python
class BearerTokenAuthentication(TokenAuthentication):
    keyword = "Bearer"
```

The tokens are exactly the same. The reason: `Bearer` is the standard word, and Swagger UI
knows it. For a bearer scheme Swagger shows one box and adds the word itself, so pasting just
the token works. With the old word `Token`, people pasted the bare token, Swagger sent it with
no word in front, and the API answered "credentials were not provided".

### Using the token in each tool

The rule is always the same: add one header, `Authorization: Bearer <your token>`.

| Tool | How |
|---|---|
| curl | `curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/v1/expenses/` |
| Swagger UI | **Authorize**, then paste only the token |
| Python | `requests.get(url, headers={"Authorization": f"Bearer {token}"})` |
| JavaScript | `fetch(url, {headers: {Authorization: "Bearer " + token}})` |

## Cookies: what they are and how this project uses them

A **cookie** is a small note that the server asks the browser to store. From then on the
**browser sends it back automatically** on every request to that site. A **token** is
different: you attach it yourself, on purpose.

The **API does not use cookies at all**. Two cookies exist in this project, and both belong to
the browser pages (the dashboard and the admin site). These are the real values, measured on the
running app:

| Cookie | When it appears | What it is for | Readable by JavaScript? | Lifetime |
|---|---|---|:---:|---|
| `csrftoken` | When you open a page with a form, such as the login page | A secret that protects form submissions from forgery (see CSRF below) | Yes | 364 days |
| `sessionid` | After you sign in at `/accounts/login/` (or `/admin/`) | Says "this browser is signed in as sam" | **No** (`HttpOnly`) | 14 days |

More about `sessionid`:

- It holds only a **random id**. Your real session data stays on the server, in the table `django_session`.
- `HttpOnly` means scripts on the page cannot read it, which protects it from theft by injected code.
- `SameSite=Lax` (on both cookies) means the browser does not send them on most cross-site requests.
- Logging out (`POST /accounts/logout/`) deletes the session.
- Calling `register` or `login` **through the API does not create a `sessionid`**. The API gives you a token instead.

### Token or cookie? The main differences

| | API token | Session cookie |
|---|---|---|
| Who attaches it to a request | You (the `Authorization` header) | The browser, automatically |
| Used by | curl, Swagger, mobile apps, scripts | The dashboard and `/admin/` |
| Obtained from | `/auth/register/` or `/auth/login/` | `/accounts/login/` |
| Stored | Table `authtoken_token`, never expires | Table `django_session`, 14 days |
| Accepted by the API | **Yes** | **No** |
| Needs CSRF protection | No | Yes (for form submissions) |

### CSRF in plain words

Because browsers attach cookies automatically, a malicious website could make your browser
send a request to a site where you are signed in, and your `sessionid` would go along with it.
**CSRF protection** stops that: a form that changes data must also carry the secret from the
`csrftoken` cookie, which a malicious site cannot read. That is why the dashboard login form
contains a hidden CSRF field.

The API sidesteps the whole problem. It ignores cookies, so a forged request from another
website carries no token and is refused with `401`. A token is only ever sent by code that
deliberately adds the header.

## Swagger and cookies

Swagger UI's **Authorize** box now has **one entry**, `bearerAuth`. There is no cookie box.
Earlier versions of this project listed a `cookieAuth` entry too. It did nothing useful,
because Swagger cannot create cookies, and it confused people into pasting the token in two places.

What happens if your browser also holds a dashboard session cookie? Nothing, because the API
ignores it. These results were measured on the running app:

| What is sent | Result |
|---|---|
| Nothing (no header, no cookie) | `401` `Authentication credentials were not provided.` |
| Session cookie only, a read (GET) | `401`: the cookie is not accepted |
| Session cookie only, a change (POST) | `401`: the cookie is not accepted |
| `Authorization: Bearer <valid token>` | `200` or `201`: accepted |
| Valid Bearer token **and** a session cookie | `201`: the token is used, the cookie is ignored |

So you do not need a private window to test the API. The cookie cannot interfere.

## Problems found in Swagger and how they were fixed

| What you saw | Real cause | Fix |
|---|---|---|
| **Login's Execute button did nothing** | The login form defaulted to the content type `x-www-form-urlencoded`. In that mode Swagger sends no request at all when Execute is clicked, and shows no error. | Login accepts **JSON only** (`parser_classes = [JSONParser]`). Swagger now shows a JSON box, like register, and Execute works. A form body to the API gets `415`. |
| **"Authentication credentials were not provided" after pasting the token** | The token was pasted without the word in front of it. Swagger sent `Authorization: 9944b0...`, and the API found no scheme word. | The `Bearer` scheme (above). Pasting only the token now works. |
| **Two Authorize boxes (`cookieAuth` and `tokenAuth`)** | The API accepted session cookies as well as tokens, so Swagger listed both. | The API accepts the token only. One box remains. |
| **Login failed with `403 CSRF Failed` when you were also signed in to the dashboard** | The login endpoint accepted the session cookie, which requires a CSRF secret that Swagger does not send. | Login ignores cookies and any `Authorization` header. It needs only a username and password. |

Several automated tests keep these from coming back (`LoginIgnoresBrowserSessionTests`
in `expenses/tests/test_auth_api.py`).

## Environment settings that affect authentication and cookies

Set these in `.env` or as real environment variables. Names match `.env.example`.

| Setting | What it does | Effect on authentication and cookies |
|---|---|---|
| `DEBUG` | `true` for local development, `false` otherwise | When `false`, the app turns on its security hardening: `X-Frame-Options: DENY`, no content sniffing, and the cookie flags below. When `true` those are skipped, and a built-in development `SECRET_KEY` is allowed. |
| `SECRET_KEY` | Django's master secret | Signs and verifies security-sensitive values. It ties each dashboard session to the user's password, so **changing it signs everyone out of the dashboard**. API tokens are random database values and **survive** a change. Required when `DEBUG=false`. |
| `SECURE_COOKIES` | `true` adds the `Secure` flag to `sessionid` and `csrftoken` | With `true`, browsers send both cookies **only over HTTPS** (measured: `secure=True`). They belong to the dashboard and admin, so the API is unaffected. It is read only when `DEBUG=false`, so it has no effect during local development. |
| `ALLOWED_HOSTS` | The host names the app answers to | A request for any other host name gets `400`. Cookies are tied to the host name the browser used. |
| `CSRF_TRUSTED_ORIGINS` | Origins allowed to submit forms, such as `https://app.example.com` | Needed for the dashboard and admin when the site sits behind a proxy or on another domain. Empty by default. |
| `DB_ENGINE`, `SQLITE_NAME`, `DB_*` | Which database is used | Tokens (`authtoken_token`) and sessions (`django_session`) live in this database. A new empty database means all tokens and sessions are gone. |

Fixed Django defaults that this project does **not** change through the environment:

| Default | Value | Where to change it |
|---|---|---|
| Session lifetime | 14 days | `SESSION_COOKIE_AGE` in `settings.py` |
| `sessionid` is `HttpOnly` | Yes | `SESSION_COOKIE_HTTPONLY` |
| `SameSite` on both cookies | `Lax` | `SESSION_COOKIE_SAMESITE`, `CSRF_COOKIE_SAMESITE` |
| Where sessions are stored | The database | `SESSION_ENGINE` |

## Which endpoints need a token?

| Endpoint                                   | Token needed? |
|--------------------------------------------|:-------------:|
| `POST /api/v1/auth/register/`              | No            |
| `POST /api/v1/auth/login/`                 | No            |
| `GET /api/v1/health/`                      | No            |
| `/docs/`, `/redoc/`, `/api/schema/`        | No            |
| Categories, expenses, budgets, reports     | **Yes**       |

The three open endpoints ignore the `Authorization` header completely. So a stale token left
in Swagger never stops you from registering, logging in or checking health.

## Errors you may see (all checked against the running app)

| What you did                                      | Status | Response body                                                        |
|---------------------------------------------------|:------:|----------------------------------------------------------------------|
| Sent no `Authorization` header                    | 401    | `{"detail": "Authentication credentials were not provided."}`        |
| Wrote `Token <token>` (the old word)              | 401    | `{"detail": "Authentication credentials were not provided."}`        |
| Sent the token with no word before it             | 401    | `{"detail": "Authentication credentials were not provided."}`        |
| Sent `Bearer` with a token that does not exist    | 401    | `{"detail": "Invalid token."}`                                       |
| Sent only a session cookie                        | 401    | `{"detail": "Authentication credentials were not provided."}`        |
| Logged in with a wrong password                   | 400    | `{"non_field_errors": ["Unable to log in with provided credentials."]}` |
| Sent a form body to login                         | 415    | `{"detail": "Unsupported media type ..."}`                           |
| Registered with a weak password                   | 400    | `{"password": ["This password is too common."]}`                     |
| Asked for another user's expense                  | 404    | `{"detail": "Not found."}`                                           |

Every `401` also carries the header `WWW-Authenticate: Bearer`, which tells a client which scheme to use.

**Most common mistake:** *"Authentication credentials were not provided"* does not mean the
token is wrong. It means the header was missing, or the word `Bearer` was missing or wrong. A
token that is wrong gives *"Invalid token."* instead.

## Facts about the token

- Each user has **one** token. Logging in again returns the same one.
- It **does not expire** (that is how Django REST Framework's built-in tokens behave).
- It is stored in the database table `authtoken_token` (see *How the token is generated and stored*).
- Treat it **like a password**. Anyone holding it can act as that user.
- **To revoke one:** open `/admin/`, go to **Tokens**, and delete it. The user gets a new
  token the next time they log in.
- In production, serve the API over **HTTPS** so tokens cannot be read in transit.

## Where this lives in the code

| What                              | File                       | Detail                                                        |
|-----------------------------------|----------------------------|---------------------------------------------------------------|
| The `Bearer` token check          | `expenses/authentication.py` | `BearerTokenAuthentication` (keyword `"Bearer"`)            |
| How Swagger shows it              | `expenses/authentication.py` | `BearerTokenAuthenticationScheme` (the single Authorize box) |
| Which authentication is accepted  | `config/settings.py`       | `DEFAULT_AUTHENTICATION_CLASSES` lists only the Bearer class |
| "Must be logged in" by default    | `config/settings.py`       | `DEFAULT_PERMISSION_CLASSES = [IsAuthenticated]`              |
| Token tables                      | `config/settings.py`       | `"rest_framework.authtoken"` in `INSTALLED_APPS`              |
| Token remembered in Swagger       | `config/settings.py`       | `persistAuthorization` in `SWAGGER_UI_SETTINGS` |
| Register endpoint                 | `expenses/views.py`        | `RegisterView` creates the user, then the token               |
| Login endpoint                    | `expenses/views.py`        | `LoginView`: JSON only, ignores cookies and headers           |
| Open endpoints (no token)         | `expenses/views.py`        | `authentication_classes = []` on register, login and health   |
| Per-user data                     | `expenses/views.py`        | `OwnedModelViewSet` filters every query by `owner`            |
| Dashboard login                   | `config/urls.py`           | `/accounts/login/` uses Django's `LoginView` (sessions)       |
| Cookie flags (`Secure`, etc.)     | `config/settings.py`       | `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` (from `SECURE_COOKIES`) |

## Possible upgrades

- **Expiring tokens (JWT):** short-lived access tokens plus refresh tokens.
- **Rate limiting:** DRF's throttling to slow down password guessing on the login endpoint.
- **Email verification:** confirm addresses before activating accounts.

These are not needed for this project, but they are the usual next steps for a production API.
