from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.fleet.models import Bus
from apps.geography.models import Stop
from apps.journeys.models import Journey


class DemoScenario(models.Model):
    class Status(models.TextChoices):
        READY = "ready", "Ready"
        RUNNING = "running", "Running"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        FAILED = "failed", "Failed"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="demo_scenarios",
        on_delete=models.CASCADE,
    )
    bus = models.ForeignKey(Bus, related_name="demo_scenarios", null=True, blank=True, on_delete=models.PROTECT)
    journey = models.ForeignKey(
        Journey, related_name="demo_scenarios", null=True, blank=True, on_delete=models.PROTECT,
    )
    name = models.CharField(max_length=120)
    source_label = models.CharField(max_length=160)
    destination_label = models.CharField(max_length=160)
    notes = models.TextField(blank=True, max_length=2000)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.READY)
    current_stop_index = models.PositiveIntegerField(default=0)
    target_stop_index = models.PositiveIntegerField(default=0)
    geometry_index = models.DecimalField(max_digits=10, decimal_places=6, default=0)
    movement_ticks = models.PositiveSmallIntegerField(default=0)
    current_latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    current_longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    last_gps_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.name} — internal demo"


class DemoBooking(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Demo confirmed"
        CANCELLED = "cancelled", "Demo cancelled"

    scenario = models.OneToOneField(DemoScenario, related_name="demo_booking", on_delete=models.CASCADE)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="demo_bookings", on_delete=models.PROTECT,
    )
    seat_number = models.CharField(max_length=16, default="DEMO")
    boarding_stop = models.ForeignKey(Stop, related_name="demo_boarding_bookings", on_delete=models.PROTECT)
    destination_stop = models.ForeignKey(Stop, related_name="demo_destination_bookings", on_delete=models.PROTECT)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CONFIRMED)
    last_processed_stop_index = models.PositiveIntegerField(null=True, blank=True)
    last_destination_distance_m = models.PositiveIntegerField(null=True, blank=True)
    alerts_paused = models.BooleanField(default=False)
    boarding_alerts_stopped = models.BooleanField(default=False)
    destination_alerts_stopped = models.BooleanField(default=False)
    reminders_cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.scenario.name} — isolated demo booking"


class DemoGPSUpdate(models.Model):
    scenario = models.ForeignKey(DemoScenario, related_name="gps_updates", on_delete=models.CASCADE)
    event_id = models.UUIDField(unique=True)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    recorded_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-recorded_at",)
        indexes = [models.Index(fields=("scenario", "-recorded_at"))]


class DemoAlertEvent(models.Model):
    class Channel(models.TextChoices):
        VOICE = "voice", "Simulated voice"
        SMS = "sms", "Simulated SMS"

    class Status(models.TextChoices):
        SIMULATED = "simulated", "Simulated"
        CANCELLED = "cancelled", "Cancelled"
        CREATED = "created", "Created"
        QUEUED = "queued", "Queued"
        SENT_SIMULATED = "sent_simulated", "Sent (simulated)"
        DELIVERED_SIMULATED = "delivered_simulated", "Delivered (simulated)"
        FAILED_SIMULATED = "failed_simulated", "Failed (simulated)"

    demo_booking = models.ForeignKey(DemoBooking, related_name="alert_events", on_delete=models.CASCADE)
    stage = models.CharField(max_length=40)
    channel = models.CharField(max_length=8, choices=Channel.choices)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.SIMULATED)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("demo_booking", "stage", "channel"),
                name="unique_demo_alert_stage_channel",
            ),
        ]
        indexes = [models.Index(fields=("demo_booking", "status"))]


class DemoPassengerResponse(models.Model):
    class Action(models.TextChoices):
        ON_BUS = "on_bus", "I am in the bus"
        COMING = "coming", "I am coming"
        MISSED_BUS = "missed_bus", "I missed the bus"
        PAUSE_ALERTS = "pause_alerts", "Pause alerts"
        RESUME_ALERTS = "resume_alerts", "Resume alerts"
        CANCEL_REMINDERS = "cancel_reminders", "Cancel reminders"
        ARRIVED = "arrived", "I have arrived"
        HUMAN_SUPPORT = "human_support", "Human support requested"

    demo_booking = models.ForeignKey(
        DemoBooking, related_name="passenger_responses", on_delete=models.CASCADE,
    )
    action = models.CharField(max_length=24, choices=Action.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("demo_booking", "created_at"))]


class DemoSessionEvent(models.Model):
    class Type(models.TextChoices):
        SESSION_CREATED = "demo_session_created", "Demo session created"
        BUS_SELECTED = "bus_selected", "Bus selected"
        JOURNEY_SELECTED = "journey_selected", "Journey selected"
        BOOKING_CREATED = "demo_booking_created", "Demo booking created"
        BUS_STARTED = "bus_started", "Bus started"
        GPS_UPDATED = "gps_updated", "GPS updated"
        STOP_SELECTED = "stop_selected", "Stop selected"
        STOP_REACHED = "stop_reached", "Stop reached"
        BOARDING_ALERT = "boarding_alert_triggered", "Boarding alert triggered"
        DESTINATION_ALERT = "destination_alert_triggered", "Destination alert triggered"
        CALL_INITIATED = "call_initiated", "Call initiated"
        CALL_RINGING = "call_ringing", "Call ringing"
        CALL_CONNECTED = "call_connected", "Call connected"
        CALL_MESSAGE_PLAYING = "call_message_playing", "Call message playing"
        CALL_RESPONSE_RECEIVED = "call_response_received", "Call response received"
        CALL_COMPLETED = "call_completed", "Call completed"
        CALL_MISSED = "call_missed", "Call missed"
        CALL_FAILED = "call_failed", "Call failed"
        CALL_CANCELLED = "call_cancelled", "Call cancelled"
        SMS_CREATED = "sms_created", "SMS created"
        SMS_DELIVERED = "sms_delivered_simulated", "SMS delivered (simulated)"
        SMS_CANCELLED = "sms_cancelled", "SMS cancelled"
        PASSENGER_RESPONSE = "passenger_response_received", "Passenger response received"
        HUMAN_SUPPORT = "human_support_requested", "Human support requested"
        BUS_PAUSED = "bus_paused", "Bus paused"
        BUS_RESUMED = "bus_resumed", "Bus resumed"
        DEMO_ENDED = "demo_ended", "Demo ended"
        DEMO_CANCELLED = "demo_cancelled", "Demo cancelled"
        DEMO_FAILED = "demo_failed", "Demo failed"
        CONTROL_ACTION_FAILED = "control_action_failed", "Control action failed"

    class Status(models.TextChoices):
        SUCCESS = "success", "Success"
        SIMULATED = "simulated", "Simulated"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    scenario = models.ForeignKey(
        DemoScenario, related_name="events", on_delete=models.CASCADE,
    )
    demo_booking = models.ForeignKey(
        DemoBooking, related_name="session_events",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    event_type = models.CharField(max_length=48, choices=Type.choices)
    description = models.CharField(max_length=240)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SUCCESS)
    metadata = models.JSONField(default=dict, blank=True)
    idempotency_key = models.CharField(max_length=180, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        indexes = [
            models.Index(fields=("scenario", "created_at")),
            models.Index(fields=("event_type", "status")),
        ]


class DemoSupportRequest(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESOLVED = "resolved", "Resolved"

    demo_booking = models.OneToOneField(
        DemoBooking, related_name="support_request", on_delete=models.CASCADE,
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="demo_support_requests",
        on_delete=models.PROTECT,
    )
    description = models.CharField(max_length=240, default="Passenger requested demo human support.")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)


class DemoCallSimulation(models.Model):
    class Status(models.TextChoices):
        INITIATED = "initiated", "Call initiated"
        RINGING = "ringing", "Ringing"
        CONNECTED = "connected", "Connected"
        MESSAGE_PLAYING = "message_playing", "Message playing"
        RESPONSE_RECEIVED = "response_received", "Response received"
        COMPLETED = "completed", "Completed"
        MISSED = "missed", "Missed"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    alert_event = models.OneToOneField(
        DemoAlertEvent, related_name="call_simulation", on_delete=models.CASCADE,
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INITIATED)
    voice_language = models.CharField(max_length=8, default="en-IN")
    started_at = models.DateTimeField(auto_now_add=True)
    connected_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-started_at",)
