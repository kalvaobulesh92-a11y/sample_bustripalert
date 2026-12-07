import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.geography.models import Stop
from apps.journeys.models import Journey


def default_payment_hold_expiry():
    return timezone.now() + timedelta(minutes=10)


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Pending payment"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentStatus(models.TextChoices):
        NOT_PAID = "not_paid", "Not paid"
        SIMULATED = "simulated", "Simulated payment"

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="bookings", on_delete=models.PROTECT)
    journey = models.ForeignKey(Journey, related_name="bookings", on_delete=models.PROTECT)
    seat_number = models.CharField(max_length=16)
    boarding_stop = models.ForeignKey(Stop, related_name="boarding_bookings", null=True, blank=True, on_delete=models.PROTECT)
    destination_stop = models.ForeignKey(Stop, related_name="destination_bookings", null=True, blank=True, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_PAYMENT)
    payment_status = models.CharField(max_length=12, choices=PaymentStatus.choices, default=PaymentStatus.NOT_PAID)
    hold_expires_at = models.DateTimeField(default=default_payment_hold_expiry, null=True, blank=True)
    last_processed_stop_index = models.PositiveIntegerField(null=True, blank=True)
    last_destination_distance_m = models.PositiveIntegerField(null=True, blank=True)
    alerts_paused = models.BooleanField(default=False)
    boarding_alerts_stopped = models.BooleanField(default=False)
    destination_alerts_stopped = models.BooleanField(default=False)
    reminders_cancelled_at = models.DateTimeField(null=True, blank=True)
    ticket_code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("journey", "seat_number"),
                condition=Q(status__in=("pending_payment", "confirmed")),
                name="unique_active_journey_seat",
            ),
        ]
        indexes = [models.Index(fields=("customer", "status"))]

    def __str__(self):
        return f"{self.ticket_code} — {self.seat_number}"
