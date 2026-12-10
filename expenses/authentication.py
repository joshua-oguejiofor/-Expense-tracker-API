"""
API authentication: one token per user, sent as `Authorization: Bearer <token>`.

The tokens are Django REST Framework's normal tokens (table `authtoken_token`). Only the word
in front of the token differs ("Bearer" instead of "Token" [known to Swagger]). That lets Swagger UI add the word
for you, so you paste just the token into the Authorize box.
"""
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import TokenAuthentication


class BearerTokenAuthentication(TokenAuthentication):
    """Reads `Authorization: Bearer <token>` and finds the user that owns the token."""

    keyword = "Bearer"


class BearerTokenAuthenticationScheme(OpenApiAuthenticationExtension):
    """Describes the Bearer scheme in the API docs."""
    
    target_class = "expenses.authentication.BearerTokenAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "description": "Paste only the token. Swagger adds the Bearer automatically.",
        }
