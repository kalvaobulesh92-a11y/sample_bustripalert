from rest_framework.permissions import BasePermission

from apps.accounts.models import User


class IsInternalDemoUser(BasePermission):
    message = "Internal demo account access is required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.DEMO
        )
