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

    demo_booking = models.ForeignKey(DemoBooking, related_name="alert_events", on_delete=models.CASCADE)
    stage = models.CharField(max_length=40)
    channel = models.CharField(max_length=8, choices=Channel.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SIMULATED)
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
