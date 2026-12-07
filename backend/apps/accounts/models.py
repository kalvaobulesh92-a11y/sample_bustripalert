from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        OPERATOR = "operator", "Operator"
        ADMIN = "admin", "Platform admin"
        DEMO = "demo", "Internal demo"

    class VoiceLanguage(models.TextChoices):
        ENGLISH = "en-IN", "English"
        TELUGU = "te-IN", "Telugu"
        HINDI = "hi-IN", "Hindi"
        URDU = "ur-IN", "Urdu"

    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=16, blank=True)
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.CUSTOMER)
    preferred_voice_language = models.CharField(max_length=8, choices=VoiceLanguage.choices, default=VoiceLanguage.ENGLISH)
    voice_alerts_enabled = models.BooleanField(default=True)
    sms_alerts_enabled = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    def __str__(self):
        return self.username
