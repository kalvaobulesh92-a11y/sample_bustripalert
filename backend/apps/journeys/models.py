from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.fleet.models import Bus
from apps.geography.models import Route


class RTCFeed(models.Model):
    class Provider(models.TextChoices):
        APSRTC = "APSRTC", "APSRTC"
        TGSRTC = "TGSRTC", "TGSRTC"

    class SourceType(models.TextChoices):
        OFFICIAL = "OFFICIAL", "Official"
        AUTHORIZED = "AUTHORIZED", "Authorized third-party"
        COMMUNITY = "COMMUNITY", "Community-maintained"

    provider = models.CharField(max_length=8, choices=Provider.choices)
    source_type = models.CharField(max_length=16, choices=SourceType.choices, default=SourceType.OFFICIAL)
    source_name = models.CharField(max_length=200, blank=True)
    version = models.CharField(max_length=64)
    source_url = models.URLField(max_length=500)
    attribution = models.CharField(max_length=240)
    license_name = models.CharField(max_length=200, blank=True)
    license_url = models.URLField(max_length=500, blank=True)
    data_as_of = models.DateField(null=True, blank=True)
    freshness_note = models.CharField(max_length=240, blank=True)
    rights_confirmed = models.BooleanField(default=False)
    imported_at = models.DateTimeField(auto_now_add=True)
    last_successful_update = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("provider", "source_type", "version"),
                name="unique_rtc_source_feed_version",
            ),
        ]
        ordering = ("provider", "-imported_at")

    @property
    def source_notice(self):
        if self.provider == self.Provider.APSRTC and self.source_type == self.SourceType.COMMUNITY:
            return "Unofficial community data – not verified or endorsed by APSRTC."
        return ""

    def __str__(self):
        return f"{self.provider} {self.source_type.lower()} feed {self.version[:12]}"


class RTCFeedImportAttempt(models.Model):
    class Status(models.TextChoices):
        RUNNING = "RUNNING", "Running"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"

    provider = models.CharField(max_length=8, choices=RTCFeed.Provider.choices)
    source_type = models.CharField(max_length=16, choices=RTCFeed.SourceType.choices)
    source_name = models.CharField(max_length=200, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    version = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.RUNNING)
    record_count = models.PositiveIntegerField(default=0)
    failure_reason = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-started_at",)
        indexes = [
            models.Index(
                fields=("provider", "source_type", "started_at"),
                name="rtc_import_status_idx",
            ),
        ]

    def __str__(self):
        return f"{self.provider} {self.source_type.lower()} import {self.status.lower()}"


class RTCService(models.Model):
    feed = models.ForeignKey(RTCFeed, related_name="services", on_delete=models.PROTECT)
    service_code = models.CharField(max_length=120)
    service_name = models.CharField(max_length=240)
    external_route_id = models.CharField(max_length=160)
    external_trip_id = models.CharField(max_length=160)
    external_service_id = models.CharField(max_length=160, blank=True)
    route = models.ForeignKey(Route, related_name="rtc_services", on_delete=models.PROTECT)
    stop_times = models.JSONField(default=list)
    route_geometry = models.JSONField(default=list, blank=True)
    service_calendar = models.JSONField(default=dict)
    search_document = models.CharField(max_length=2000, blank=True)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("feed", "external_trip_id"),
                name="unique_rtc_feed_trip",
            ),
        ]
        indexes = [
            models.Index(fields=("feed", "is_verified", "is_active")),
            models.Index(fields=("service_code", "service_name")),
        ]
        ordering = ("service_code", "service_name")

    @property
    def provider(self):
        return self.feed.provider

    @property
    def source_stop(self):
        return self.route.source

    @property
    def destination_stop(self):
        return self.route.destination

    def operates_on(self, service_date):
        calendar = self.service_calendar
        exception = calendar.get("exceptions", {}).get(service_date.isoformat())
        if exception is not None:
            return bool(exception)

        start_date = calendar.get("start_date")
        end_date = calendar.get("end_date")
        if start_date and service_date.isoformat() < start_date:
            return False
        if end_date and service_date.isoformat() > end_date:
            return False
        return service_date.weekday() in calendar.get("service_days", [])

    def __str__(self):
        return f"{self.feed.provider} {self.service_code} - {self.service_name}"


class Journey(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Upcoming"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    bus = models.ForeignKey(Bus, related_name="journeys", null=True, blank=True, on_delete=models.PROTECT)
    rtc_service = models.ForeignKey(
        RTCService, related_name="journeys", null=True, blank=True, on_delete=models.PROTECT,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="created_journeys", null=True, blank=True, on_delete=models.PROTECT,
    )
    route = models.ForeignKey(Route, related_name="journeys", on_delete=models.PROTECT)
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField(null=True, blank=True)
    seat_capacity = models.PositiveIntegerField(null=True, blank=True)
    seat_numbers = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SCHEDULED)
    demo_eligible = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("departure_time",)
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(bus__isnull=False, rtc_service__isnull=True)
                    | Q(bus__isnull=True, rtc_service__isnull=False, created_by__isnull=False)
                ),
                name="journey_has_one_transport_source",
            ),
            models.UniqueConstraint(
                fields=("created_by", "rtc_service", "departure_time"),
                condition=Q(rtc_service__isnull=False),
                name="unique_operator_rtc_journey_departure",
            ),
        ]
        indexes = [
            models.Index(fields=("status", "departure_time")),
            models.Index(fields=("bus", "departure_time")),
            models.Index(fields=("created_by", "departure_time")),
        ]

    def clean(self):
        if self.demo_eligible and (not self.bus_id or self.rtc_service_id):
            raise ValidationError({"demo_eligible": "Only private-bus journeys can be enabled for internal demos."})
        if self.arrival_time and self.arrival_time <= self.departure_time:
            raise ValidationError({"arrival_time": "Arrival must be after departure."})
        if self.bus_id and self.route_id and not self.route.verified:
            raise ValidationError({"route": "Journeys require a verified route."})
        if self.rtc_service_id and self.route_id and self.route_id != self.rtc_service.route_id:
            raise ValidationError({"route": "RTC journeys must use the selected service's verified route."})
        if self.rtc_service_id and (not self.seat_capacity or not self.seat_numbers):
            raise ValidationError("RTC journeys require a BusTripAlert seat capacity and layout.")

    @property
    def bookable(self):
        route_ready = (
            self.route.verified
            and self.route.source.verified
            and self.route.destination.verified
            and not self.route.route_stops.exclude(stop__verified=True).exists()
        )
        transport_ready = (
            self.bus.active and self.bus.verified and self.bus.operator.is_active
            if self.bus_id
            else (
                self.rtc_service.is_active
                and self.rtc_service.feed.is_active
                and self.rtc_service.feed.rights_confirmed
                and self.rtc_service.is_verified
                and self.created_by.is_active
            )
        )
        return (
            self.status == self.Status.SCHEDULED
            and self.departure_time > timezone.now()
            and transport_ready
            and route_ready
        )

    @property
    def operator_id(self):
        return self.bus.operator_id if self.bus_id else self.created_by_id

    @property
    def available_seat_numbers(self):
        return self.seat_numbers or (self.bus.seat_numbers if self.bus_id else [])

    @property
    def available_seat_capacity(self):
        return self.seat_capacity or (self.bus.capacity if self.bus_id else 0)

    @property
    def transport_display(self):
        if self.rtc_service_id:
            return f"{self.rtc_service.feed.provider} {self.rtc_service.service_code}"
        return self.bus.bus_name or self.bus.registration_number

    def __str__(self):
        return f"{self.transport_display} — {self.route} ({self.departure_time:%Y-%m-%d})"
