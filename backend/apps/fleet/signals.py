"""Signals ensuring every OPERATOR user gets a linked Operator profile transactionally."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import User, UserRole
from apps.fleet.services import ensure_operator_for_user


@receiver(post_save, sender=User)
def create_operator_profile_on_user_save(sender, instance: User, created: bool, **kwargs):
    if instance.role == UserRole.OPERATOR:
        # Ensure linked Operator profile exists without auto-verifying
        ensure_operator_for_user(instance)
