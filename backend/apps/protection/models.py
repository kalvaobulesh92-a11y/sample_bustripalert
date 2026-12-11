"""Backend-driven, idempotent Journey Protection Engine models."""

from django.conf import settings
from django.db import models

from apps.bookings.models import Booking
from apps.journeys.models import Journey, JourneyStop


class ProtectionSession(models.Model):
    """Per-booking passenger protection state from pre-boarding through alighting."""

    class BoardingStatus(models.TextChoices):
        WAITING = "WAITING", "Waiting for Bus"
        BOARDING_SOON = "BOARDING_SOON", "Bus Approaching Boarding Stop"
        AT_BOARDING_STOP = "AT_BOARDING_STOP", "Bus at Boarding Stop"
        GRACE_ACTIVE = "GRACE_ACTIVE", "Passenger Coming (Grace Window)"
        BOARDED = "BOARDED", "Boarded Confirmed"
        MISSED_ASSISTANCE = "MISSED_ASSISTANCE", "Missed Bus Assistance Active"
        REMINDERS_CANCELLED = "REMINDERS_CANCELLED", "Boarding Reminders Cancelled"
        PAUSED = "PAUSED", "Alerts Paused"
        BOUNDARY_EXITED = "BOUNDARY_EXITED", "Boarding Window Exited"

    class DestinationStatus(models.TextChoices):
        NOT_STARTED = "NOT_STARTED", "Destination Monitoring Pending"
        APPROACHING_3KM = "APPROACHING_3KM", "3 km Before Destination"
        APPROACHING_2KM = "APPROACHING_2KM", "2 km Before Destination"
        AT_DESTINATION = "AT_DESTINATION", "Arrived at Destination"
        CONFIRMED_ALIGHTED = "CONFIRMED_ALIGHTED", "Passenger Confirmed Alighting"
        COMPLETED = "COMPLETED", "Journey Completed"

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="protection_session")
    passenger = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="protection_sessions",
    )
    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name="protection_sessions")
    boarding_stop = models.ForeignKey(JourneyStop, on_delete=models.PROTECT, related_name="+")
    destination_stop = models.ForeignKey(JourneyStop, on_delete=models.PROTECT, related_name="+")
    boarding_status = models.CharField(
        max_length=25,
        choices=BoardingStatus.choices,
        default=BoardingStatus.WAITING,
        db_index=True,
    )
    destination_status = models.CharField(
        max_length=25,
        choices=DestinationStatus.choices,
        default=DestinationStatus.NOT_STARTED,
        db_index=True,
    )
    is_paused = models.BooleanField(default=False)
    boarding_reminders_cancelled = models.BooleanField(default=False)
    destination_reminders_stopped = models.BooleanField(default=False)
    grace_until_stop_order = models.PositiveIntegerField(null=True, blank=True)
    boarding_calls_sent = models.PositiveIntegerField(default=0)
    boarding_sms_sent = models.PositiveIntegerField(default=0)
    destination_calls_sent = models.PositiveIntegerField(default=0)
    destination_sms_sent = models.PositiveIntegerField(default=0)
    is_demo = models.BooleanField(default=False, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["journey", "is_demo"]),
            models.Index(fields=["passenger", "destination_status"]),
        ]

    def __str__(self):
        return f"Protection<{self.booking.booking_reference}: B={self.boarding_status}, D={self.destination_status}>"


class AlertDispatchLog(models.Model):
    """Idempotency ledger preventing duplicate stage alerts."""

    class Category(models.TextChoices):
        BOARDING = "BOARDING", "Boarding"
        DESTINATION = "DESTINATION", "Destination"

    protection_session = models.ForeignKey(
        ProtectionSession,
        on_delete=models.CASCADE,
        related_name="alert_logs",
    )
    alert_category = models.CharField(max_length=20, choices=Category.choices)
    stage_code = models.CharField(max_length=32)
    call_dispatched = models.BooleanField(default=False)
    sms_dispatched = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["protection_session", "alert_category", "stage_code"],
                name="uniq_protection_stage_alert",
            ),
        ]

    def __str__(self):
        return f"{self.protection_session_id}:{self.alert_category}:{self.stage_code}"


class PassengerResponse(models.Model):
    """Passenger interaction with boarding or destination protection alerts."""

    class Action(models.TextChoices):
        I_AM_IN_THE_BUS = "I_AM_IN_THE_BUS", "I AM IN THE BUS"
        I_AM_COMING = "I_AM_COMING", "I AM COMING"
        I_MISSED_THE_BUS = "I_MISSED_THE_BUS", "I MISSED THE BUS"
        CANCEL_REMINDERS = "CANCEL_REMINDERS", "CANCEL REMINDERS"
        PAUSE_ALERTS = "PAUSE_ALERTS", "PAUSE ALERTS"
        RESUME_ALERTS = "RESUME_ALERTS", "RESUME ALERTS"
        HUMAN_SUPPORT = "HUMAN_SUPPORT", "HUMAN SUPPORT"
        CONFIRM_DESTINATION_ALIGHT = "CONFIRM_DESTINATION_ALIGHT", "CONFIRM DESTINATION ALIGHT"

    class Channel(models.TextChoices):
        VOICE_SIM = "VOICE_SIM", "Simulated Voice Call"
        TEXT_INPUT = "TEXT_INPUT", "Text Fallback"
        CLICK_ACTION = "CLICK_ACTION", "Click Button"
        SMS_REPLY = "SMS_REPLY", "Simulated SMS Reply"

    protection_session = models.ForeignKey(
        ProtectionSession,
        on_delete=models.CASCADE,
        related_name="responses",
    )
    passenger = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="protection_responses")
    action = models.CharField(max_length=35, choices=Action.choices)
    response_channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.CLICK_ACTION)
    raw_text = models.TextField(blank=True)
    system_note = models.TextField(blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.passenger_id} -> {self.action}"
