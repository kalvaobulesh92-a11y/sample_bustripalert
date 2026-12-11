"""Verified geography, bus stop, custom pickup approval, and route models."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


lat_validators = [MinValueValidator(-90.0), MaxValueValidator(90.0)]
lng_validators = [MinValueValidator(-180.0), MaxValueValidator(180.0)]


class ApprovalStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Review"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class LocationDataSource(models.Model):
    """Tracks provenance, licensing, and verification of imported geography datasets."""

    name = models.CharField(max_length=120, unique=True)
    source_url = models.URLField(blank=True)
    license_info = models.CharField(max_length=255, blank=True)
    verification_notes = models.TextField(blank=True)
    is_verified = models.BooleanField(default=True)
    last_imported_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class State(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=10, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class District(models.Model):
    state = models.ForeignKey(State, on_delete=models.CASCADE, related_name="districts")
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["state", "name"], name="uniq_district_per_state"),
        ]

    def __str__(self):
        return f"{self.name}, {self.state.code}"


class City(models.Model):
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name="cities")
    name = models.CharField(max_length=120)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lat_validators)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lng_validators)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Cities"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["district", "name"], name="uniq_city_per_district"),
        ]

    def __str__(self):
        return self.name


class Mandal(models.Model):
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name="mandals")
    name = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["district", "name"], name="uniq_mandal_per_district"),
        ]

    def __str__(self):
        return f"{self.name} Mandal"


class Locality(models.Model):
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name="localities")
    mandal = models.ForeignKey(Mandal, on_delete=models.SET_NULL, null=True, blank=True, related_name="localities")
    name = models.CharField(max_length=120)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lat_validators, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lng_validators, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Localities"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["city", "name"], name="uniq_locality_per_city"),
        ]

    def __str__(self):
        return f"{self.name}, {self.city.name}"


class Village(models.Model):
    mandal = models.ForeignKey(Mandal, on_delete=models.CASCADE, related_name="villages")
    name = models.CharField(max_length=120)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lat_validators, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lng_validators, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["mandal", "name"], name="uniq_village_per_mandal"),
        ]

    def __str__(self):
        return self.name


class BusStop(models.Model):
    """Verified bus station, city stop, or admin-approved custom pickup point."""

    class GPSVerificationStatus(models.TextChoices):
        PENDING = "PENDING", "Pending Verification"
        VERIFIED = "VERIFIED", "Verified"
        REJECTED = "REJECTED", "Rejected"

    class StopType(models.TextChoices):
        BUS_STATION = "BUS_STATION", "Bus Station / Terminal"
        CITY_STOP = "CITY_STOP", "City Bus Stop"
        HIGHWAY_PICKUP = "HIGHWAY_PICKUP", "Highway Pickup Point"
        CUSTOM_PICKUP = "CUSTOM_PICKUP", "Operator Custom Pickup"
        LANDMARK_STOP = "LANDMARK_STOP", "Landmark Stop"

    class SourceType(models.TextChoices):
        VERIFIED_DATASET = "VERIFIED_DATASET", "Verified Dataset"
        ADMIN_CREATED = "ADMIN_CREATED", "Admin Created"
        OPERATOR_SUBMITTED = "OPERATOR_SUBMITTED", "Operator Submitted"
        RTC_OPEN_DATA = "RTC_OPEN_DATA", "RTC Open Data"

    name = models.CharField(max_length=150, db_index=True)
    code = models.CharField(max_length=40, unique=True, db_index=True)
    stop_type = models.CharField(max_length=30, choices=StopType.choices, default=StopType.CITY_STOP)
    state = models.ForeignKey(State, on_delete=models.PROTECT, related_name="bus_stops")
    district = models.ForeignKey(District, on_delete=models.PROTECT, related_name="bus_stops")
    city = models.ForeignKey(City, on_delete=models.PROTECT, null=True, blank=True, related_name="bus_stops")
    locality = models.ForeignKey(Locality, on_delete=models.SET_NULL, null=True, blank=True, related_name="bus_stops")
    address = models.CharField(max_length=255, blank=True)
    landmark_notes = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lat_validators)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lng_validators)
    gps_verification_status = models.CharField(
        max_length=20,
        choices=GPSVerificationStatus.choices,
        default=GPSVerificationStatus.PENDING,
        db_index=True,
    )
    source_type = models.CharField(max_length=30, choices=SourceType.choices, default=SourceType.VERIFIED_DATASET)
    data_source = models.ForeignKey(
        LocationDataSource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bus_stops",
    )
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.APPROVED,
        db_index=True,
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submitted_stops",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_stops",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["approval_status", "is_active"]),
            models.Index(fields=["city", "approval_status"]),
        ]

    def clean(self):
        if float(self.latitude) == 0.0 and float(self.longitude) == 0.0:
            raise ValidationError("Coordinates cannot be (0, 0).")

    def __str__(self):
        city_label = self.city.name if self.city else self.district.name
        return f"{self.name} ({city_label})"


class Landmark(models.Model):
    bus_stop = models.ForeignKey(BusStop, on_delete=models.CASCADE, related_name="landmarks")
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name="landmarks")
    name = models.CharField(max_length=150)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lat_validators)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lng_validators)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} near {self.bus_stop.name}"


class LocationAlias(models.Model):
    """Alternative spellings, abbreviations, and spacing-normalized tokens for BusStop search."""

    bus_stop = models.ForeignKey(BusStop, on_delete=models.CASCADE, related_name="aliases")
    alias = models.CharField(max_length=150, db_index=True)
    normalized_alias = models.CharField(max_length=150, db_index=True)

    class Meta:
        verbose_name_plural = "Location Aliases"
        constraints = [
            models.UniqueConstraint(fields=["bus_stop", "normalized_alias"], name="uniq_stop_normalized_alias"),
        ]

    def save(self, *args, **kwargs):
        import re

        self.normalized_alias = re.sub(r"[^a-z0-9]", "", self.alias.lower())
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.alias} -> {self.bus_stop.code}"


class LocationApproval(models.Model):
    """Tracks operator custom pickup requests and coordinate change re-approvals."""

    bus_stop = models.ForeignKey(BusStop, on_delete=models.CASCADE, related_name="approval_requests")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="location_requests",
    )
    proposed_name = models.CharField(max_length=150)
    proposed_latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lat_validators)
    proposed_longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=lng_validators)
    proposed_address = models.CharField(max_length=255, blank=True)
    change_reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_locations",
    )
    review_notes = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"LocationApproval<{self.proposed_name}: {self.status}>"


class Route(models.Model):
    """Approved directional bus route with ordered stops and coordinate geometry."""

    class GeometryStatus(models.TextChoices):
        UNAVAILABLE = "UNAVAILABLE", "Unavailable"
        UNVERIFIED = "UNVERIFIED", "Unverified"
        VERIFIED = "VERIFIED", "Verified"

    name = models.CharField(max_length=180)
    code = models.CharField(max_length=50, unique=True, db_index=True)
    origin_stop = models.ForeignKey(BusStop, on_delete=models.PROTECT, related_name="origin_routes")
    destination_stop = models.ForeignKey(BusStop, on_delete=models.PROTECT, related_name="destination_routes")
    total_distance_km = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    estimated_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    geometry = models.JSONField(default=list, blank=True, help_text="Ordered list of [lat, lng] coordinates.")
    geometry_status = models.CharField(
        max_length=20,
        choices=GeometryStatus.choices,
        default=GeometryStatus.UNVERIFIED,
    )
    route_data_source = models.ForeignKey(
        LocationDataSource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="routes",
    )
    source_url = models.URLField(blank=True)
    verification_notes = models.TextField(blank=True)
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.APPROVED,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def clean(self):
        if self.origin_stop_id and self.destination_stop_id and self.origin_stop_id == self.destination_stop_id:
            raise ValidationError("Origin and destination stops must be different.")

    def get_eligibility(self):
        route_stops = list(self.stops.select_related("bus_stop").order_by("stop_order"))
        distinct_verified = [
            rs for rs in route_stops
            if rs.bus_stop.approval_status == ApprovalStatus.APPROVED
            and rs.bus_stop.is_active
            and rs.bus_stop.latitude is not None
            and rs.bus_stop.longitude is not None
        ]
        reasons = []
        if not self.is_active:
            reasons.append("Route is inactive.")
        if self.approval_status != ApprovalStatus.APPROVED:
            reasons.append("Route is not approved.")
        if len(distinct_verified) < 15:
            reasons.append("Route needs at least 15 distinct verified stops.")
        orders = [rs.stop_order for rs in route_stops]
        if orders != sorted(set(orders)) or len(set(orders)) != len(orders):
            reasons.append("Route stop ordering is invalid.")
        if route_stops:
            if route_stops[0].bus_stop_id != self.origin_stop_id:
                reasons.append("Route origin does not match the first ordered stop.")
            if route_stops[-1].bus_stop_id != self.destination_stop_id:
                reasons.append("Route destination does not match the last ordered stop.")
        else:
            reasons.append("Route has no ordered stops.")
        return (not reasons, reasons)

    def __str__(self):
        return f"{self.code}: {self.name}"


class RouteStop(models.Model):
    """Ordered stop membership on a route."""

    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stops")
    bus_stop = models.ForeignKey(BusStop, on_delete=models.PROTECT, related_name="route_memberships")
    stop_order = models.PositiveIntegerField()
    distance_from_origin_km = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    estimated_minutes_from_origin = models.PositiveIntegerField(default=0)
    is_boarding_allowed = models.BooleanField(default=True)
    is_dropping_allowed = models.BooleanField(default=True)

    class Meta:
        ordering = ["route", "stop_order"]
        constraints = [
            models.UniqueConstraint(fields=["route", "stop_order"], name="uniq_route_stop_order"),
            models.UniqueConstraint(fields=["route", "bus_stop"], name="uniq_route_bus_stop"),
        ]

    def __str__(self):
        return f"{self.route.code} #{self.stop_order} {self.bus_stop.name}"
