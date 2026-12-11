"""Internal Demo Control Dashboard models (strictly DEMO-role isolated)."""

from django.conf import settings
from django.db import models

from apps.bookings.models import Booking
from apps.journeys.models import Journey, JourneyStop


class DemoSession(models.Model):
    """Persistent demo presentation session supporting shared multi-passenger simulation."""

    class Status(models.TextChoices):
        CONFIGURED = "CONFIGURED", "Configured"
        RUNNING = "RUNNING", "Running"
        PAUSED = "PAUSED", "Paused"
        ENDED = "ENDED", "Ended"

    demo_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="demo_sessions",
    )
    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name="demo_sessions")
    designated_customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="designated_demo_sessions",
    )
    designated_booking = models.ForeignKey(
        Booking,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="demo_sessions",
    )
    boarding_stop = models.ForeignKey(JourneyStop, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    destination_stop = models.ForeignKey(JourneyStop, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CONFIGURED, db_index=True)
    speed_multiplier = models.DecimalField(max_digits=4, decimal_places=1, default=1.0)
    current_stop_order = models.PositiveIntegerField(default=1)
    segment_progress = models.DecimalField(max_digits=5, decimal_places=4, default=0)
    current_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    current_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"DemoSession#{self.id} J{self.journey_id} ({self.status})"


class DemoMovementEvent(models.Model):
    """Audit of demo movement steps along stored route geometry."""

    class Action(models.TextChoices):
        START = "START", "Start Bus"
        STEP = "STEP", "Smooth Step"
        NEXT_STOP = "NEXT_STOP", "Next Stop"
        PREVIOUS_STOP = "PREVIOUS_STOP", "Previous Stop"
        PAUSE = "PAUSE", "Pause"
        RESUME = "RESUME", "Resume"
        END = "END", "End Demo"

    demo_session = models.ForeignKey(DemoSession, on_delete=models.CASCADE, related_name="movement_events")
    action = models.CharField(max_length=20, choices=Action.choices)
    from_stop_order = models.PositiveIntegerField(null=True, blank=True)
    to_stop_order = models.PositiveIntegerField(null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class DemoEventLog(models.Model):
    """Event timeline for the internal demo presentation."""

    demo_session = models.ForeignKey(DemoSession, on_delete=models.CASCADE, related_name="event_logs")
    event_type = models.CharField(max_length=60)
    summary = models.CharField(max_length=255)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
