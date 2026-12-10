from django.contrib.auth import get_user_model
from rest_framework.test import APIClient, APITestCase

from expenses.tests.helpers import PASSWORD, create_user

REGISTER_URL = "/api/v1/auth/register/"
LOGIN_URL = "/api/v1/auth/login/"


class RegisterTests(APITestCase):
    def test_register_returns_a_working_token(self):
        response = self.client.post(
            REGISTER_URL, {"username": "newuser", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["username"], "newuser")

        authed = APIClient()
        authed.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['token']}")
        self.assertEqual(authed.get("/api/v1/expenses/").status_code, 200)

    def test_password_is_hashed_not_stored_in_plain_text(self):
        self.client.post(REGISTER_URL, {"username": "newuser", "password": PASSWORD}, format="json")
        stored = get_user_model().objects.get(username="newuser").password
        self.assertNotEqual(stored, PASSWORD)

    def test_duplicate_username_is_rejected_case_insensitively(self):
        create_user("alice")
        response = self.client.post(
            REGISTER_URL, {"username": "ALICE", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.json())

    def test_weak_password_is_rejected(self):
        for weak in ("123", "password", "12345678"):
            response = self.client.post(
                REGISTER_URL, {"username": "weak", "password": weak}, format="json"
            )
            self.assertEqual(response.status_code, 400, weak)
            self.assertIn("password", response.json())

    def test_missing_fields_are_rejected(self):
        response = self.client.post(REGISTER_URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {"username", "password"})

    def test_password_is_never_returned(self):
        response = self.client.post(
            REGISTER_URL, {"username": "newuser", "password": PASSWORD}, format="json"
        )
        self.assertNotIn("password", response.json())


class LoginTests(APITestCase):
    def setUp(self):
        create_user("alice")

    def test_login_returns_token(self):
        response = self.client.post(
            LOGIN_URL, {"username": "alice", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.json())

    def test_wrong_password_is_rejected(self):
        response = self.client.post(
            LOGIN_URL, {"username": "alice", "password": "wrong"}, format="json"
        )
        self.assertEqual(response.status_code, 400)


class AccessControlTests(APITestCase):
    def test_protected_endpoints_require_a_token(self):
        for url in ("/api/v1/categories/", "/api/v1/expenses/", "/api/v1/budgets/",
                    "/api/v1/reports/summary/", "/api/v1/reports/trend/"):
            self.assertEqual(self.client.get(url).status_code, 401, url)

    def test_invalid_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
        self.assertEqual(self.client.get("/api/v1/expenses/").status_code, 401)

    def test_health_check_is_public(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_api_docs_are_public(self):
        self.assertEqual(self.client.get("/api/schema/").status_code, 200)
        self.assertEqual(self.client.get("/docs/").status_code, 200)
        self.assertEqual(self.client.get("/redoc/").status_code, 200)


class ApiDocsAuthenticationTests(APITestCase):
    """Swagger should show a padlock only on endpoints that really need a token."""

    def operation(self, path, method):
        schema = self.client.get("/api/schema/", {"format": "json"}).json()
        return schema["paths"][path][method]

    def test_register_login_and_health_show_no_padlock(self):
        for path, method in (("/api/v1/auth/register/", "post"),
                             ("/api/v1/auth/login/", "post"),
                             ("/api/v1/health/", "get")):
            operation = self.operation(path, method)
            self.assertNotIn("bearerAuth", str(operation.get("security", [])), path)

    def test_protected_endpoints_offer_bearer_authentication(self):
        operation = self.operation("/api/v1/expenses/", "get")
        self.assertIn({"bearerAuth": []}, operation["security"])


class LoginIgnoresBrowserSessionTests(APITestCase):
    """Regression tests for the Swagger problems: login must always work, and cookies are not API credentials."""

    def browser_with_dashboard_session(self):
        create_user("alice")
        browser = APIClient(enforce_csrf_checks=True)
        browser.login(username="alice", password=PASSWORD)  # creates the sessionid cookie
        return browser

    def get_token(self, username="alice"):
        return self.client.post(
            LOGIN_URL, {"username": username, "password": PASSWORD}, format="json"
        ).json()["token"]

    def test_login_works_with_an_active_session_and_csrf_checks_on(self):
        browser = self.browser_with_dashboard_session()
        response = browser.post(
            LOGIN_URL, {"username": "alice", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.json())

    def test_a_session_cookie_alone_does_not_authenticate_api_calls(self):
        browser = self.browser_with_dashboard_session()
        self.assertEqual(browser.get("/api/v1/expenses/").status_code, 401)
        response = browser.post("/api/v1/expenses/", {"title": "Tea", "amount": "2.50"},
                                format="json")
        self.assertEqual(response.status_code, 401)

    def test_bearer_token_works_even_when_a_session_cookie_is_present(self):
        browser = self.browser_with_dashboard_session()
        browser.credentials(HTTP_AUTHORIZATION=f"Bearer {self.get_token()}")
        response = browser.post("/api/v1/expenses/", {"title": "Tea", "amount": "2.50"},
                                format="json")
        self.assertEqual(response.status_code, 201)

    def test_login_register_and_health_ignore_the_authorization_header(self):
        create_user("alice")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer stale-token-from-an-old-session")
        login = self.client.post(LOGIN_URL, {"username": "alice", "password": PASSWORD},
                                 format="json")
        register = self.client.post(REGISTER_URL, {"username": "bob", "password": PASSWORD},
                                    format="json")
        self.assertEqual(login.status_code, 200)
        self.assertEqual(register.status_code, 201)
        self.assertEqual(self.client.get("/api/v1/health/").status_code, 200)

    def test_the_old_token_word_is_rejected(self):
        create_user("alice")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.get_token()}")
        self.assertEqual(self.client.get("/api/v1/expenses/").status_code, 401)

    def test_a_bare_token_without_the_word_bearer_is_rejected(self):
        create_user("alice")
        self.client.credentials(HTTP_AUTHORIZATION=self.get_token())
        response = self.client.get("/api/v1/expenses/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"detail": "Authentication credentials were not provided."})

    def test_401_responses_tell_clients_to_use_bearer(self):
        response = self.client.get("/api/v1/expenses/")
        self.assertEqual(response["WWW-Authenticate"], "Bearer")

    def test_login_accepts_json_only(self):
        create_user("alice")
        response = self.client.post(LOGIN_URL, {"username": "alice", "password": PASSWORD})
        self.assertEqual(response.status_code, 415)
