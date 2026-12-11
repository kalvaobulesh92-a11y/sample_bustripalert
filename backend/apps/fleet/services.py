"""Concurrency-safe Operator lifecycle services."""

from django.db import IntegrityError, transaction
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import UserRole
from apps.fleet.models import Operator, VerificationStatus


def ensure_operator_for_user(user) -> Operator:
    """Retrieve or safely create the linked Operator profile for an OPERATOR user.
    Handles concurrent dashboard requests without raising 'No Operator matches the given query.'
    or IntegrityError, while preserving PENDING verification until explicitly approved by Admin.
    """
    if not user or not user.is_authenticated or user.role != UserRole.OPERATOR:
        raise PermissionDenied("Only accounts with the OPERATOR role have an operator profile.")

    existing = Operator.objects.filter(owner=user).first()
    if existing:
        return existing

    base_name = f"{(user.full_name or 'Operator').strip()} Travels"
    try:
        with transaction.atomic():
            existing = Operator.objects.filter(owner=user).first()
            if existing:
                return existing

            company_name = base_name
            suffix = 2
            while Operator.objects.filter(company_name=company_name).exists():
                company_name = f"{base_name} ({suffix})"
                suffix += 1

            return Operator.objects.create(
                owner=user,
                company_name=company_name,
                operator_type=Operator.OperatorType.PRIVATE,
                contact_phone=user.phone_number,
                contact_email=user.email,
                verification_status=VerificationStatus.PENDING,
            )
    except IntegrityError:
        return Operator.objects.get(owner=user)
