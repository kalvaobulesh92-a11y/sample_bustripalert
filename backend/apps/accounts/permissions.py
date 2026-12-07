from rest_framework.permissions import BasePermission


class IsCustomer(BasePermission):
    message = "Customer access is required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "customer"
        )
