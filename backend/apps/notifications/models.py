"""Simulated AI calls, simulated SMS messages, and in-app notifications."""

from django.conf import settings
from django.db import models

from apps.accounts.models import VoiceLanguage
from apps.protection.models import ProtectionSession


class SimulatedCall(models.Model):
    """Browser-based simulated incoming AI call (zero external telecom cost)."""

    class Status(models.TextChoices):
        RINGING = "RINGING", "Ringing"
        ANSWERED = "ANSWERED", "Answered"
        MISSED = "MISSED", "Missed"
        COMPLETED = "COMPLETED", "Completed"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="simulated_calls",
    )
    protection_session = models.ForeignKey(
        ProtectionSession,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="simulated_calls",
    )
    stage_code = models.CharField(max_length=32)
    language = models.CharField(max_length=10, choices=VoiceLanguage.choices, default=VoiceLanguage.ENGLISH)
    script_text = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RINGING, db_index=True)
    passenger_action = models.CharField(max_length=40, blank=True)
    is_simulated = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    answered_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"SimCall<{self.recipient_id} {self.stage_code} {self.status}>"


class SimulatedSMS(models.Model):
    """Simulated SMS record — explicitly labelled as simulated."""

    class DeliveryStatus(models.TextChoices):
        SIMULATED_DELIVERED = "SIMULATED_DELIVERED", "Simulated Delivered"
        SIMULATED_QUEUED = "SIMULATED_QUEUED", "Simulated Queued"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="simulated_sms",
    )
    protection_session = models.ForeignKey(
        ProtectionSession,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="simulated_sms",
    )
    stage_code = models.CharField(max_length=32)
    language = models.CharField(max_length=10, choices=VoiceLanguage.choices, default=VoiceLanguage.ENGLISH)
    message_content = models.TextField()
    trigger_reason = models.CharField(max_length=120)
    delivery_status = models.CharField(
        max_length=25,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.SIMULATED_DELIVERED,
    )
    is_simulated = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Simulated SMS"
        verbose_name_plural = "Simulated SMS"
        ordering = ["-created_at"]

    def __str__(self):
        return f"SimSMS<{self.recipient_id} {self.stage_code}>"


class Notification(models.Model):
    """Persistent in-app notification with deduplication event_key."""

    class Category(models.TextChoices):
        BOOKING = "BOOKING", "Booking"
        BOARDING_ALERT = "BOARDING_ALERT", "Boarding Alert"
        DESTINATION_ALERT = "DESTINATION_ALERT", "Destination Alert"
        TRACKING = "TRACKING", "Tracking"
        SUPPORT = "SUPPORT", "Support"
        SYSTEM = "SYSTEM", "System"
        DEMO = "DEMO", "Demo"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    event_key = models.CharField(max_length=120, blank=True, db_index=True)
    category = models.CharField(max_length=25, choices=Category.choices, default=Category.SYSTEM)
    title = models.CharField(max_length=160)
    body = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Notification<{self.recipient_id}: {self.title}>"
