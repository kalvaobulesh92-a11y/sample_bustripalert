"""Account, role, profile, preference, and audit log models."""

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


phone_validator = RegexValidator(
    regex=r"^\+?[0-9]{10,15}$",
    message="Phone number must contain 10 to 15 digits (optional leading +).",
)


class UserRole(models.TextChoices):
    CUSTOMER = "CUSTOMER", "Customer"
    OPERATOR = "OPERATOR", "Operator"
    ADMIN = "ADMIN", "Admin"
    DEMO = "DEMO", "Demo"


class VoiceLanguage(models.TextChoices):
    ENGLISH = "en", "English"
    TELUGU = "te", "Telugu"
    HINDI = "hi", "Hindi"
    URDU = "ur", "Urdu"


class UserManager(BaseUserManager):
    """Custom manager using email as the authentication identifier."""

    def create_user(self, email, phone_number, full_name, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required.")
        if not phone_number:
            raise ValueError("Phone number is required.")
        if not full_name:
            raise ValueError("Full name is required.")

        email = self.normalize_email(email).lower()
        extra_fields.setdefault("role", UserRole.CUSTOMER)
        extra_fields.setdefault("preferred_voice_language", VoiceLanguage.ENGLISH)

        user = self.model(
            email=email,
            phone_number=phone_number.strip(),
            full_name=full_name.strip(),
            **extra_fields,
        )
        user.set_password(password)
        user.full_clean(exclude=["password"])
        user.save(using=self._db)
        return user

    def create_superuser(self, email, phone_number, full_name, password=None, **extra_fields):
        extra_fields["role"] = UserRole.ADMIN
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["is_verified"] = True
        return self.create_user(email, phone_number, full_name, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Core user model supporting CUSTOMER, OPERATOR, ADMIN, and DEMO roles."""

    email = models.EmailField(unique=True, db_index=True)
    phone_number = models.CharField(
        max_length=20,
        unique=True,
        validators=[phone_validator],
        db_index=True,
    )
    full_name = models.CharField(max_length=150)
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.CUSTOMER,
        db_index=True,
    )
    preferred_voice_language = models.CharField(
        max_length=10,
        choices=VoiceLanguage.choices,
        default=VoiceLanguage.ENGLISH,
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["phone_number", "full_name"]

    class Meta:
        ordering = ["-date_joined"]
        indexes = [
            models.Index(fields=["role", "is_active"]),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.role})"


class CustomerProfile(models.Model):
    """Passenger-specific preferences and emergency contact metadata."""

    class AlertMode(models.TextChoices):
        CALL_AND_SMS = "CALL_AND_SMS", "Simulated Call & SMS"
        SMS_ONLY = "SMS_ONLY", "Simulated SMS Only"
        IN_APP_ONLY = "IN_APP_ONLY", "In-App Only"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="customer_profile",
    )
    emergency_contact_name = models.CharField(max_length=150, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    preferred_alert_mode = models.CharField(
        max_length=20,
        choices=AlertMode.choices,
        default=AlertMode.CALL_AND_SMS,
    )
    default_city_name = models.CharField(max_length=100, default="Hyderabad")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"CustomerProfile<{self.user.email}>"


class AdminProfile(models.Model):
    """Administrative staff profile metadata."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="admin_profile",
    )
    department = models.CharField(max_length=100, default="Platform Operations")
    employee_code = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"AdminProfile<{self.user.email}>"


class UserPreferences(models.Model):
    """UI and notification preferences per user."""

    class ThemeChoice(models.TextChoices):
        LIGHT = "light", "Light"
        DARK = "dark", "Dark"
        SYSTEM = "system", "System"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="preferences",
    )
    theme = models.CharField(max_length=15, choices=ThemeChoice.choices, default=ThemeChoice.LIGHT)
    sms_alerts_enabled = models.BooleanField(default=True)
    call_alerts_enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Preferences<{self.user.email}>"


class AuditLog(models.Model):
    """Immutable audit log of important administrative and security actions."""

    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=120, db_index=True)
    target_type = models.CharField(max_length=80, db_index=True)
    target_id = models.CharField(max_length=80, blank=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} on {self.target_type}:{self.target_id}"
