import os
from getpass import getpass

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.journeys.models import RTCService


PANEL_USERS = (
    ("bus_customer", User.Role.CUSTOMER, "BUS_CUSTOMER_EMAIL"),
    ("bus_operator", User.Role.OPERATOR, "BUS_OPERATOR_EMAIL"),
    ("bus_admin", User.Role.ADMIN, "BUS_ADMIN_EMAIL"),
    ("bus_demo", User.Role.DEMO, "BUS_DEMO_EMAIL"),
)


class Command(BaseCommand):
    help = "Create the designated customer, operator, admin, and internal demo accounts."

    def handle(self, *args, **options):
        existing_users = []
        new_users = []
        seen_emails = set()

        for username, role, _email_variable in PANEL_USERS:
            existing = User.objects.filter(username__iexact=username).first()
            if existing is not None:
                self._validate_existing(existing, username, role)
                existing_users.append(username)

        for username, role, email_variable in PANEL_USERS:
            if username in existing_users:
                continue

            email = os.getenv(email_variable, "").strip()
            if not email:
                email = input(f"Unique email for {username}: ").strip()
            if not email:
                raise CommandError(f"An email address is required for {username}.")
            normalized_email = email.casefold()
            if normalized_email in seen_emails or User.objects.filter(email__iexact=email).exists():
                raise CommandError(f"The email for {username} is already assigned to another account.")
            seen_emails.add(normalized_email)

            password = getpass(f"Password for {username}: ")
            confirmation = getpass(f"Confirm password for {username}: ")
            if not password or password != confirmation:
                raise CommandError(f"Passwords for {username} must be non-empty and match.")

            user = User(
                username=username,
                email=email,
                role=role,
                is_active=True,
                is_staff=role == User.Role.ADMIN,
                is_superuser=False,
            )
            try:
                validate_password(password, user=user)
                user.set_password(password)
                user.full_clean()
            except ValidationError as error:
                raise CommandError(f"Invalid account details for {username}: {'; '.join(error.messages)}") from error

            new_users.append(user)

        username_in_progress = "panel accounts"
        try:
            with transaction.atomic():
                for user in new_users:
                    username_in_progress = user.username
                    user.save()
                admin_user = User.objects.filter(username="bus_admin").first()
                if admin_user:
                    username_in_progress = "bus_admin permissions"
                    content_type = ContentType.objects.get_for_model(RTCService)
                    permissions = Permission.objects.filter(
                        content_type=content_type,
                        codename__in=("view_rtcservice", "change_rtcservice"),
                    )
                    admin_user.user_permissions.add(*permissions)
        except IntegrityError as error:
            raise CommandError(
                f"Could not create {username_in_progress}; the username, email, or permissions may conflict."
            ) from error

        for username in existing_users:
            self.stdout.write(f"{username}: already exists; left unchanged.")
        for user in new_users:
            self.stdout.write(f"{user.username}: created.")

        self.stdout.write(self.style.SUCCESS(f"Panel account setup complete ({len(new_users)} created)."))

    def _validate_existing(self, user, username, role):
        expected_staff = role == User.Role.ADMIN
        if (
            user.username != username
            or user.role != role
            or not user.is_active
            or user.is_staff != expected_staff
            or user.is_superuser
        ):
            raise CommandError(
                f"The existing {username} account does not match the required role or active/staff settings; "
                "it was not modified."
            )
        try:
            user.full_clean(exclude=("password",))
        except ValidationError as error:
            raise CommandError(
                f"The existing {username} account has invalid required fields; it was not modified: "
                f"{'; '.join(error.messages)}"
            ) from error
