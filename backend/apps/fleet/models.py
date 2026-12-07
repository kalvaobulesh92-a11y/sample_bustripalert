from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Bus(models.Model):
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="buses", on_delete=models.PROTECT)
    registration_number = models.CharField(max_length=32)
    bus_name = models.CharField(max_length=120, blank=True)
    fleet_name = models.CharField(max_length=120, blank=True)
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    seat_numbers = models.JSONField(default=list)
    verified = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    demo_eligible = models.BooleanField(default=False)

    class Meta:
        ordering = ("registration_number",)
        constraints = [models.UniqueConstraint(fields=("registration_number",), name="unique_bus_registration")]
        indexes = [models.Index(fields=("operator", "active", "verified"))]

    def __str__(self):
        return self.bus_name or self.registration_number
