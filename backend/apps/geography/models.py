from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


class Stop(models.Model):
    name = models.CharField(max_length=160)
    locality = models.CharField(max_length=160, blank=True)
    source_description = models.TextField(blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    source = models.CharField(max_length=200, blank=True)
    source_type = models.CharField(max_length=60, blank=True)
    external_id = models.CharField(max_length=200, unique=True, null=True, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    source_license = models.CharField(max_length=240, blank=True)
    verification_status = models.CharField(max_length=80, blank=True)
    last_updated_at = models.DateField(null=True, blank=True)
    last_verified_at = models.DateField(null=True, blank=True)
    verified = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ("name",)
        indexes = [models.Index(fields=("verified", "name"))]

    def __str__(self):
        return self.name


class Route(models.Model):
    name = models.CharField(max_length=160)
    route_code = models.CharField(max_length=120, blank=True)
    source = models.ForeignKey(Stop, related_name="routes_from", on_delete=models.PROTECT)
    destination = models.ForeignKey(Stop, related_name="routes_to", on_delete=models.PROTECT)
    verified = models.BooleanField(default=False)
    source_attribution = models.CharField(max_length=200, blank=True)
    source_type = models.CharField(max_length=60, blank=True)
    external_id = models.CharField(max_length=200, unique=True, null=True, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    source_license = models.CharField(max_length=240, blank=True)
    verification_status = models.CharField(max_length=80, blank=True)
    route_geometry = models.JSONField(null=True, blank=True)
    route_distance_km = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    estimated_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    last_updated_at = models.DateField(null=True, blank=True)
    last_verified_at = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ("name",)
        constraints = [models.CheckConstraint(condition=~models.Q(source=models.F("destination")), name="route_distinct_endpoints")]

    def __str__(self):
        return self.name


class RouteDatasetImport(models.Model):
    dataset_id = models.CharField(max_length=120, unique=True)
    source_snapshot_date = models.DateField()
    source_feed_version = models.CharField(max_length=64)
    source_archive_sha256 = models.CharField(max_length=64)
    location_count = models.PositiveIntegerField()
    route_count = models.PositiveIntegerField()
    route_stop_count = models.PositiveIntegerField()
    geometry_count = models.PositiveIntegerField()
    last_imported_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-last_imported_at",)

    def __str__(self):
        return f"{self.dataset_id} imported {self.last_imported_at:%Y-%m-%d %H:%M}"


class RouteStop(models.Model):
    route = models.ForeignKey(Route, related_name="route_stops", on_delete=models.CASCADE)
    stop = models.ForeignKey(Stop, on_delete=models.PROTECT)
    sequence = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ("sequence",)
        constraints = [
            models.UniqueConstraint(fields=("route", "sequence"), name="unique_route_stop_sequence"),
            models.UniqueConstraint(fields=("route", "stop"), name="unique_stop_per_route"),
        ]

    def __str__(self):
        return f"{self.route}: {self.sequence} — {self.stop}"
