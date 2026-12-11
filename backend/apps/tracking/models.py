"""Provider-independent vehicle GPS tracking models."""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.journeys.models import Journey, JourneyStop


lat_validators = [MinValueValidator(-90.0), MaxValueValidator(90.0)]
lng_validators = [MinValueValidator(-180.0), MaxValueValidator(180.0)]


class VehicleTrackingSession(models.Model):
    """Current authoritative tracking state for a journey."""

    class SourceType(models.TextChoices):
        OPERATOR_GPS = "OPERATOR_GPS", "Operator GPS"
        AUTHORIZED_PROVIDER = "AUTHORIZED_PROVIDER", "Authorized GPS Provider"
        DEMO_SIMULATION = "DEMO_SIMULATION", "Internal Demo Simulation"
        UNAVAILABLE = "UNAVAILABLE", "No GPS Connected"

    class TrackingStatus(models.TextChoices):
        LIVE = "LIVE", "Live"
        STALE = "STALE", "Stale"
        UNAVAILABLE = "UNAVAILABLE", "Unavailable"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"

    journey = models.OneToOneField(Journey, on_delete=models.CASCADE, related_name="tracking_session")
    source_type = models.CharField(max_length=30, choices=SourceType.choices, default=SourceType.UNAVAILABLE)
    tracking_status = models.CharField(
        max_length=20,
        choices=TrackingStatus.choices,
        default=TrackingStatus.UNAVAILABLE,
        db_index=True,
    )
    current_latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True, validators=lat_validators
    )
    current_longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True, validators=lng_validators
    )
    speed_kmh = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    heading = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    current_stop = models.ForeignKey(
        JourneyStop, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    next_stop = models.ForeignKey(
        JourneyStop, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    current_stop_order = models.PositiveIntegerField(default=0)
    progress_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    last_gps_at = models.DateTimeField(null=True, blank=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Tracking<J{self.journey_id}: {self.tracking_status}>"


class GPSLocation(models.Model):
    """Historical GPS pings, clearly isolating demo telemetry from production telemetry."""

    tracking_session = models.ForeignKey(
        VehicleTrackingSession,
        on_delete=models.CASCADE,
        related_name="gps_logs",
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lat_validators)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lng_validators)
    speed_kmh = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    accuracy_meters = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    source_type = models.CharField(
        max_length=30,
        choices=VehicleTrackingSession.SourceType.choices,
        default=VehicleTrackingSession.SourceType.OPERATOR_GPS,
    )
    is_valid = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    recorded_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-recorded_at"]
        indexes = [
            models.Index(fields=["tracking_session", "is_demo", "-recorded_at"]),
        ]

    def __str__(self):
        return f"GPS({self.latitude}, {self.longitude}) @ {self.recorded_at}"
