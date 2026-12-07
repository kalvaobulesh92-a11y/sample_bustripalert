import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.journeys.models import Journey


class GPSUpdate(models.Model):
    journey = models.ForeignKey(Journey, related_name="gps_updates", on_delete=models.CASCADE)
    event_id = models.UUIDField(default=uuid.uuid4, unique=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    recorded_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-recorded_at",)
        indexes = [models.Index(fields=("journey", "-recorded_at"))]

    def __str__(self):
        return f"{self.journey_id} @ {self.recorded_at.isoformat()}"
