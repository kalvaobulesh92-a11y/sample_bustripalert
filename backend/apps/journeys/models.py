"""Journey scheduling, ordered stop assignments, and RTC provider references."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.fleet.models import Bus, Operator
from apps.geography.models import BusStop, Route


class Journey(models.Model):
    """Scheduled or active bus trip along an approved route."""

    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        BOARDING = "BOARDING", "Boarding"
        IN_TRANSIT = "IN_TRANSIT", "In Transit"
        DELAYED = "DELAYED", "Delayed"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    class EligibilityStatus(models.TextChoices):
        ELIGIBLE = "ELIGIBLE", "Eligible"
        PENDING_APPROVAL = "PENDING_APPROVAL", "Pending Approval"
        INELIGIBLE = "INELIGIBLE", "Ineligible"

    class SourceProvider(models.TextChoices):
        PRIVATE_OPERATOR = "PRIVATE_OPERATOR", "Private Operator (BusTripAlert)"
        APSRTC_REF = "APSRTC_REF", "APSRTC Reference"
        TGSRTC_REF = "TGSRTC_REF", "TGSRTC Reference"

    operator = models.ForeignKey(Operator, on_delete=models.CASCADE, related_name="journeys")
    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="journeys")
    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name="journeys")
    service_number = models.CharField(max_length=60, blank=True, db_index=True)
    journey_name = models.CharField(max_length=160, blank=True)
    journey_date = models.DateField(db_index=True)
    departure_datetime = models.DateTimeField(db_index=True)
    arrival_datetime = models.DateTimeField()
    base_fare = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED, db_index=True)
    eligibility_status = models.CharField(
        max_length=25,
        choices=EligibilityStatus.choices,
        default=EligibilityStatus.ELIGIBLE,
        db_index=True,
    )
    is_bookable = models.BooleanField(default=True, db_index=True)
    source_provider = models.CharField(
        max_length=25,
        choices=SourceProvider.choices,
        default=SourceProvider.PRIVATE_OPERATOR,
        db_index=True,
    )
    rtc_reference_code = models.CharField(max_length=80, blank=True, db_index=True)
    is_demo_eligible = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_journeys",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["departure_datetime"]
        indexes = [
            models.Index(fields=["journey_date", "status", "eligibility_status"]),
            models.Index(fields=["source_provider", "is_bookable"]),
        ]

    def clean(self):
        if self.bus_id and self.operator_id and self.bus.operator_id != self.operator_id:
            raise ValidationError("Selected bus does not belong to the journey operator.")
        if self.departure_datetime and self.arrival_datetime and self.arrival_datetime <= self.departure_datetime:
            raise ValidationError("Arrival time must be after departure time.")
        if self.source_provider in (self.SourceProvider.APSRTC_REF, self.SourceProvider.TGSRTC_REF) and self.is_bookable:
            raise ValidationError("RTC reference journeys cannot be marked as BusTripAlert bookable.")

    def __str__(self):
        label = self.journey_name or self.service_number or self.bus.bus_name
        return f"{label} ({self.journey_date})"


class JourneyStop(models.Model):
    """Ordered stop on a specific journey with scheduled and actual times."""

    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name="stops")
    bus_stop = models.ForeignKey(BusStop, on_delete=models.PROTECT, related_name="journey_stops")
    stop_order = models.PositiveIntegerField()
    scheduled_arrival = models.DateTimeField(null=True, blank=True)
    scheduled_departure = models.DateTimeField(null=True, blank=True)
    actual_arrival = models.DateTimeField(null=True, blank=True)
    actual_departure = models.DateTimeField(null=True, blank=True)
    distance_from_origin_km = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    fare_from_origin = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    is_boarding_point = models.BooleanField(default=True)
    is_dropping_point = models.BooleanField(default=True)

    class Meta:
        ordering = ["journey", "stop_order"]
        constraints = [
            models.UniqueConstraint(fields=["journey", "stop_order"], name="uniq_journey_stop_order"),
            models.UniqueConstraint(fields=["journey", "bus_stop"], name="uniq_journey_bus_stop"),
        ]

    def __str__(self):
        return f"J{self.journey_id} #{self.stop_order} {self.bus_stop.name}"


class JourneyProviderReference(models.Model):
    """Metadata linking a reference journey to external RTC or GTFS open data sources.
    Strictly excludes RTC seat availability, layouts, and fares.
    """

    class ProviderName(models.TextChoices):
        APSRTC = "APSRTC", "APSRTC"
        TGSRTC = "TGSRTC", "TGSRTC"
        GTFS = "GTFS", "GTFS Open Data"

    journey = models.OneToOneField(Journey, on_delete=models.CASCADE, related_name="provider_reference")
    provider_name = models.CharField(max_length=20, choices=ProviderName.choices)
    external_service_id = models.CharField(max_length=100, blank=True)
    external_route_id = models.CharField(max_length=100, blank=True)
    source_url = models.URLField(blank=True)
    license_note = models.CharField(max_length=255, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    raw_metadata = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"{self.provider_name} Ref: {self.external_service_id}"
