"""Role-based DRF permissions and audit logging helpers."""

from rest_framework.permissions import BasePermission
from apps.accounts.models import AuditLog, UserRole


class RolePermission(BasePermission):
    """Base permission checking authenticated user's role against allowed_roles."""

    allowed_roles: tuple[str, ...] = ()

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.role in self.allowed_roles
        )


class IsCustomer(RolePermission):
    allowed_roles = (UserRole.CUSTOMER,)


class IsOperator(RolePermission):
    allowed_roles = (UserRole.OPERATOR,)


class IsAdminRole(RolePermission):
    allowed_roles = (UserRole.ADMIN,)


class IsDemoRole(RolePermission):
    allowed_roles = (UserRole.DEMO,)


class IsCustomerOrAdmin(RolePermission):
    allowed_roles = (UserRole.CUSTOMER, UserRole.ADMIN)


class IsOperatorOrAdmin(RolePermission):
    allowed_roles = (UserRole.OPERATOR, UserRole.ADMIN)


def get_client_ip(request) -> str | None:
    if not request:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_audit(actor, action: str, target_type: str, target_id="", details=None, request=None):
    """Persist an audit trail entry for administrative or security-sensitive actions."""
    AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        details=details or {},
        ip_address=get_client_ip(request),
    )
