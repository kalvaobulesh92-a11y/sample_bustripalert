from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import User


class DemoIsolationJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        authentication = super().authenticate(request)
        if authentication is None:
            return None

        user, token = authentication
        if user.role == User.Role.DEMO and not request.path.startswith(
            ("/api/v1/auth/", "/api/v1/internal/demo/")
        ):
            raise AuthenticationFailed("Internal demo accounts cannot access production APIs.")
        return user, token
