from django.db import models

from apps.bookings.models import Booking


class AlertEvent(models.Model):
    class Channel(models.TextChoices):
        VOICE = "voice", "Simulated voice"
        SMS = "sms", "Simulated SMS"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SIMULATED = "simulated", "Simulated"
        CANCELLED = "cancelled", "Cancelled"

    booking = models.ForeignKey(Booking, related_name="alert_events", on_delete=models.CASCADE)
    stage = models.CharField(max_length=40)
    channel = models.CharField(max_length=8, choices=Channel.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("created_at",)
        constraints = [
            models.UniqueConstraint(fields=("booking", "stage", "channel"), name="unique_alert_stage_channel"),
        ]
        indexes = [models.Index(fields=("booking", "status"))]

    def __str__(self):
        return f"{self.booking_id} — {self.stage} — {self.channel}"


class PassengerResponse(models.Model):
    class Action(models.TextChoices):
        ON_BUS = "on_bus", "I am in the bus"
        COMING = "coming", "I am coming"
        MISSED_BUS = "missed_bus", "I missed the bus"
        PAUSE_ALERTS = "pause_alerts", "Pause alerts"
        RESUME_ALERTS = "resume_alerts", "Resume alerts"
        CANCEL_REMINDERS = "cancel_reminders", "Cancel reminders"
        ARRIVED = "arrived", "I have arrived"
        HUMAN_SUPPORT = "human_support", "Human support requested"

    booking = models.ForeignKey(Booking, related_name="passenger_responses", on_delete=models.CASCADE)
    action = models.CharField(max_length=24, choices=Action.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("booking", "created_at"))]

    def __str__(self):
        return f"{self.booking_id} — {self.action}"
