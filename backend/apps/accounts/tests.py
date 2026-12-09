import os
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from django.contrib import admin
from django.apps import apps
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.test import override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from config.settings.base import database_settings_from_env, parse_bool
from .models import User


class AuthenticationTests(TestCase):
    @override_settings(PUBLIC_REGISTRATION_ENABLED=False)
    def test_public_registration_is_denied_when_disabled(self):
        response = APIClient().post("/api/v1/auth/register/", {
            "username": "rider", "email": "rider@example.com", "password": "SafePass!234",
            "first_name": "Rider", "phone_number": "+14155552671",
        })
        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.filter(username="rider").exists())
        self.assertEqual(APIClient().get("/api/v1/bookings/").status_code, 401)

    @override_settings(PUBLIC_REGISTRATION_ENABLED=True)
    def test_registration_creates_customer_role(self):
        response = APIClient().post("/api/v1/auth/register/", {
            "username": "rider", "email": "rider@example.com", "password": "SafePass!234",
            "first_name": "Rider", "phone_number": "+14155552671",
        })
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username="rider")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password("SafePass!234"))
        login = APIClient().post("/api/v1/auth/token/", {
            "username": "rider",
            "password": "SafePass!234",
        })
        self.assertEqual(login.status_code, 200)

    @override_settings(PUBLIC_REGISTRATION_ENABLED=True)
    def test_role_cannot_be_set_during_public_registration(self):
        response = APIClient().post("/api/v1/auth/register/", {
            "username": "operator", "email": "operator@example.com", "password": "SafePass!234",
            "role": "operator", "first_name": "Operator", "phone_number": "+14155552672",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get(username="operator").role, User.Role.CUSTOMER)

    @override_settings(PUBLIC_REGISTRATION_ENABLED=True)
    def test_registration_rejects_duplicate_username_and_email(self):
        APIClient().post("/api/v1/auth/register/", {
            "username": "rider", "email": "rider@example.com", "password": "SafePass!234",
            "first_name": "Rider", "phone_number": "+14155552671",
        })
        duplicate_username = APIClient().post("/api/v1/auth/register/", {
            "username": "rider", "email": "another@example.com", "password": "SafePass!234",
            "first_name": "Other", "phone_number": "+14155552672",
        })
        duplicate_email = APIClient().post("/api/v1/auth/register/", {
            "username": "another", "email": "rider@example.com", "password": "SafePass!234",
            "first_name": "Other", "phone_number": "+14155552673",
        })
        self.assertEqual(duplicate_username.status_code, 400)
        self.assertEqual(duplicate_email.status_code, 400)

    @override_settings(PUBLIC_REGISTRATION_ENABLED=True)
    def test_registration_requires_valid_country_code_phone_and_rejects_bad_number(self):
        client = APIClient()
        missing_phone = client.post("/api/v1/auth/register/", {
            "username": "no-phone", "email": "no-phone@example.com", "password": "SafePass!234",
            "first_name": "No Phone",
        })
        invalid_phone = client.post("/api/v1/auth/register/", {
            "username": "bad-phone", "email": "bad-phone@example.com", "password": "SafePass!234",
            "first_name": "Bad Phone", "phone_number": "555-0100",
        })
        self.assertEqual(missing_phone.status_code, 400)
        self.assertEqual(invalid_phone.status_code, 400)

    def test_profile_endpoint_requires_authentication_and_cannot_change_role(self):
        client = APIClient()
        self.assertEqual(client.get("/api/v1/auth/me/").status_code, 401)
        self.assertEqual(client.patch("/api/v1/auth/me/", {"role": "admin"}).status_code, 401)

        user = User.objects.create_user(username="rider", email="rider@example.com", password="SafePass!234")
        client.force_authenticate(user)
        response = client.patch("/api/v1/auth/me/", {"role": "admin", "first_name": "Rider"})
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertEqual(user.first_name, "Rider")

    def test_invalid_credentials_are_rejected(self):
        response = APIClient().post("/api/v1/auth/token/", {
            "username": "unknown",
            "password": "not-the-password",
        })
        self.assertEqual(response.status_code, 401)

    def test_login_returns_role_claim_and_me_returns_backend_role(self):
        user = User.objects.create_user(
            username="operator", email="operator@example.com", password="SafePass!234", role=User.Role.OPERATOR,
        )
        client = APIClient()
        response = client.post("/api/v1/auth/token/", {"username": "operator", "password": "SafePass!234"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AccessToken(response.data["access"])["role"], User.Role.OPERATOR)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        profile = client.get("/api/v1/auth/me/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["id"], user.id)
        self.assertEqual(profile.data["role"], User.Role.OPERATOR)

    def test_logout_blacklists_only_the_authenticated_users_refresh_token(self):
        user = User.objects.create_user(username="rider", email="rider@example.com", password="SafePass!234")
        other = User.objects.create_user(username="other", email="other@example.com", password="SafePass!234")
        refresh = RefreshToken.for_user(user)
        other_refresh = RefreshToken.for_user(other)
        client = APIClient()
        client.force_authenticate(user)

        rejected = client.post("/api/v1/auth/logout/", {"refresh": str(other_refresh)})
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(client.post("/api/v1/auth/logout/", {"refresh": str(refresh)}).status_code, 204)
        with self.assertRaises(TokenError):
            RefreshToken(str(refresh))
        self.assertEqual(
            client.post("/api/v1/auth/token/refresh/", {"refresh": str(refresh)}).status_code,
            401,
        )

    def test_superuser_has_platform_admin_role(self):
        user = User.objects.create_superuser("root", "root@example.com", "SafePass!234")
        self.assertEqual(user.role, User.Role.ADMIN)

    def test_demo_jwt_cannot_access_production_apis(self):
        demo = User.objects.create_user(
            username="bus_demo", email="demo@example.com", password="SafePass!234", role=User.Role.DEMO,
        )
        token = AccessToken.for_user(demo)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        self.assertEqual(client.get("/api/v1/journeys/").status_code, 401)
        self.assertEqual(client.post("/api/v1/bookings/", {}).status_code, 401)
        profile = client.get("/api/v1/auth/me/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["role"], User.Role.DEMO)
        demo_scenarios = client.get("/api/v1/internal/demo/scenarios/")
        self.assertEqual(demo_scenarios.status_code, 200)
        self.assertEqual(demo_scenarios.data["results"], [])

    def test_admin_dashboard_requires_admin_role_and_returns_aggregate_counts(self):
        admin = User.objects.create_user(
            username="platform-admin", email="admin@example.com", password="SafePass!234",
            role=User.Role.ADMIN,
        )
        User.objects.create_user(username="rider", email="rider@example.com", password="SafePass!234")
        client = APIClient()
        self.assertEqual(client.get("/api/v1/admin/dashboard/").status_code, 401)

        customer = User.objects.get(username="rider")
        client.force_authenticate(customer)
        self.assertEqual(client.get("/api/v1/admin/dashboard/").status_code, 403)

        client.force_authenticate(admin)
        response = client.get("/api/v1/admin/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["users"]["total"], 2)
        self.assertEqual(response.data["users"]["customers"], 1)
        self.assertEqual(response.data["resources"]["buses_pending_verification"], 0)
        self.assertNotIn("email", str(response.data))

    def test_every_concrete_domain_model_is_registered_in_admin(self):
        domain_models = [
            model for model in apps.get_models()
            if model._meta.app_label in {"accounts", "geography", "fleet", "journeys", "bookings", "tracking", "protection", "support"}
            and not model._meta.abstract
        ]
        missing = [model._meta.label for model in domain_models if not admin.site.is_registered(model)]
        self.assertEqual(missing, [])


class PanelUserCommandTests(TestCase):
    @mock.patch(
        "apps.accounts.management.commands.create_panel_users.getpass",
        side_effect=["SafePass!234", "SafePass!234"] * 4,
    )
    def test_creates_four_designated_accounts_and_is_idempotent(self, password_prompt):
        emails = {
            "BUS_CUSTOMER_EMAIL": "customer@example.com",
            "BUS_OPERATOR_EMAIL": "operator@example.com",
            "BUS_ADMIN_EMAIL": "admin@example.com",
            "BUS_DEMO_EMAIL": "demo@example.com",
        }
        output = StringIO()
        with mock.patch.dict(os.environ, emails):
            call_command("create_panel_users", stdout=output)

        self.assertEqual(User.objects.count(), 4)
        expected = (
            ("bus_customer", User.Role.CUSTOMER, False),
            ("bus_operator", User.Role.OPERATOR, False),
            ("bus_admin", User.Role.ADMIN, True),
            ("bus_demo", User.Role.DEMO, False),
        )
        for username, role, is_staff in expected:
            with self.subTest(username=username):
                user = User.objects.get(username=username)
                self.assertEqual(user.role, role)
                self.assertTrue(user.is_active)
                self.assertEqual(user.is_staff, is_staff)
                self.assertFalse(user.is_superuser)
                self.assertTrue(user.check_password("SafePass!234"))
                self.assertNotEqual(user.password, "SafePass!234")
                if role == User.Role.ADMIN:
                    self.assertTrue(user.has_perm("journeys.view_rtcservice"))
                    self.assertTrue(user.has_perm("journeys.change_rtcservice"))
                else:
                    self.assertFalse(user.has_perm("journeys.change_rtcservice"))
                login = APIClient().post("/api/v1/auth/token/", {
                    "username": username,
                    "password": "SafePass!234",
                })
                self.assertEqual(login.status_code, 200)
                self.assertEqual(AccessToken(login.data["access"])["role"], role)

        self.assertNotIn("SafePass!234", output.getvalue())
        password_prompt.reset_mock()
        call_command("create_panel_users", stdout=StringIO())
        self.assertEqual(User.objects.count(), 4)
        password_prompt.assert_not_called()

    @mock.patch(
        "apps.accounts.management.commands.create_panel_users.getpass",
        side_effect=["SafePass!234", "Different!234"],
    )
    def test_mismatched_password_confirmation_does_not_create_account(self, _password_prompt):
        with mock.patch.dict(os.environ, {"BUS_CUSTOMER_EMAIL": "customer@example.com"}):
            with self.assertRaisesMessage(CommandError, "must be non-empty and match"):
                call_command("create_panel_users", stdout=StringIO())
        self.assertFalse(User.objects.exists())

    def test_existing_reserved_username_with_wrong_role_is_not_modified(self):
        user = User.objects.create_user(
            username="bus_demo", email="demo@example.com", password="SafePass!234", role=User.Role.CUSTOMER,
        )
        with self.assertRaisesMessage(CommandError, "does not match the required role"):
            call_command("create_panel_users", stdout=StringIO())
        user.refresh_from_db()
        self.assertEqual(user.role, User.Role.CUSTOMER)


class EnvironmentBooleanTests(TestCase):
    def test_debug_parses_true_false_and_numeric_forms(self):
        for value in ("True", "true", "1"):
            with self.subTest(value=value):
                self.assertTrue(parse_bool(value, name="DJANGO_DEBUG", default=False))
        for value in ("False", "false", "0"):
            with self.subTest(value=value):
                self.assertFalse(parse_bool(value, name="DJANGO_DEBUG", default=True))

    def test_debug_uses_default_only_when_unset(self):
        self.assertTrue(parse_bool(None, name="DJANGO_DEBUG", default=True))
        self.assertFalse(parse_bool(None, name="DJANGO_DEBUG", default=False))

    def test_invalid_debug_value_fails_clearly(self):
        with self.assertRaisesRegex(ValueError, "DJANGO_DEBUG must be a boolean"):
            parse_bool("sometimes", name="DJANGO_DEBUG", default=False)


class DatabaseEnvironmentTests(TestCase):
    def test_explicit_development_override_uses_sqlite_over_tidb(self):
        database = database_settings_from_env({
            "DJANGO_ENV": "development",
            "DJANGO_USE_SQLITE": "true",
            "TIDB_HOST": "gateway.example",
        }, debug=True)["default"]

        self.assertEqual(database["ENGINE"], "django.db.backends.sqlite3")

    def test_sqlite_override_is_rejected_outside_development(self):
        with self.assertRaisesRegex(RuntimeError, "only be enabled in development"):
            database_settings_from_env({
                "DJANGO_ENV": "production",
                "DJANGO_USE_SQLITE": "true",
            }, debug=False)

    def test_tidb_environment_builds_tls_verified_mysql_configuration(self):
        with TemporaryDirectory() as directory:
            ca_path = Path(directory) / "tidb-ca.pem"
            ca_path.write_text("test certificate", encoding="utf-8")
            database = database_settings_from_env({
                "TIDB_HOST": "gateway.example",
                "TIDB_PORT": "4000",
                "TIDB_USER": "unit-test-user",
                "TIDB_PASSWORD": "unit-test-password",
                "TIDB_DATABASE": "bustripalert_db",
                "CA_PATH": str(ca_path),
            }, debug=True)["default"]

        self.assertEqual(database["ENGINE"], "django.db.backends.mysql")
        self.assertEqual(database["PORT"], 4000)
        self.assertEqual(database["OPTIONS"], {"ssl": {"ca": str(ca_path)}})
        self.assertEqual(database["NAME"], "bustripalert_db")

    def test_tidb_requires_an_existing_absolute_ca_path(self):
        with self.assertRaisesRegex(RuntimeError, "CA_PATH must be an absolute path"):
            database_settings_from_env({
                "TIDB_HOST": "gateway.example",
                "TIDB_USER": "unit-test-user",
                "TIDB_PASSWORD": "unit-test-password",
                "TIDB_DATABASE": "bustripalert_db",
                "CA_PATH": "relative-ca.pem",
            }, debug=True)

    def test_database_url_and_tidb_variables_cannot_be_mixed(self):
        with self.assertRaisesRegex(RuntimeError, "Configure either DATABASE_URL or TIDB"):
            database_settings_from_env({
                "DATABASE_URL": "postgresql://user:password@localhost/db",
                "TIDB_HOST": "gateway.example",
            }, debug=True)

    def test_default_database_remains_sqlite_when_only_tidb_port_is_set(self):
        database = database_settings_from_env({"TIDB_PORT": "4000"}, debug=True)["default"]
        self.assertEqual(database["ENGINE"], "django.db.backends.sqlite3")

    def test_production_requires_configured_database_url_or_tidb(self):
        with self.assertRaisesRegex(RuntimeError, "Set DATABASE_URL for production"):
            database_settings_from_env({
                "DJANGO_ENV": "production",
                "DJANGO_USE_SQLITE": "false",
            }, debug=False)
