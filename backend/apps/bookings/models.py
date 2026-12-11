"""Seat holds, bookings, booking status history, and simulated payments."""

import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.fleet.models import Seat
from apps.journeys.models import Journey, JourneyStop


class SeatHold(models.Model):
    """Temporary time-bounded seat hold prior to booking confirmation."""

    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name="seat_holds")
    seat = models.ForeignKey(Seat, on_delete=models.CASCADE, related_name="holds")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seat_holds")
    boarding_stop = models.ForeignKey(JourneyStop, on_delete=models.CASCADE, related_name="+")
    destination_stop = models.ForeignKey(JourneyStop, on_delete=models.CASCADE, related_name="+")
    hold_token = models.UUIDField(default=uuid.uuid4, editable=False, db_index=True)
    expires_at = models.DateTimeField(db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["journey", "seat", "is_active", "expires_at"]),
        ]

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"Hold {self.seat.seat_number} on J{self.journey_id} by {self.user_id}"


class Booking(models.Model):
    """Passenger booking on a verified private journey with journey protection."""

    class Status(models.TextChoices):
        PENDING_PAYMENT = "PENDING_PAYMENT", "Pending Simulated Payment"
        CONFIRMED = "CONFIRMED", "Confirmed"
        BOARDED = "BOARDED", "Boarded"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        ASSISTANCE_REQUESTED = "ASSISTANCE_REQUESTED", "Missed Bus Assistance Requested"

    booking_reference = models.CharField(max_length=32, unique=True, db_index=True)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings")
    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name="bookings")
    boarding_stop = models.ForeignKey(JourneyStop, on_delete=models.PROTECT, related_name="boarding_bookings")
    destination_stop = models.ForeignKey(JourneyStop, on_delete=models.PROTECT, related_name="destination_bookings")
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.PENDING_PAYMENT, db_index=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    passenger_count = models.PositiveIntegerField(default=1)
    protection_enabled = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["journey", "status"]),
        ]

    def clean(self):
        if self.boarding_stop_id and self.destination_stop_id:
            if self.boarding_stop.journey_id != self.journey_id or self.destination_stop.journey_id != self.journey_id:
                raise ValidationError("Boarding and destination stops must belong to the selected journey.")
            if self.boarding_stop.stop_order >= self.destination_stop.stop_order:
                raise ValidationError("Boarding stop must occur strictly before destination stop.")

    def __str__(self):
        return f"{self.booking_reference} ({self.status})"


class BookingSeat(models.Model):
    """Seat allocation for a booking, validated against overlapping journey segments."""

    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="booked_seats")
    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name="booked_seats")
    seat = models.ForeignKey(Seat, on_delete=models.PROTECT, related_name="booking_allocations")
    passenger_name = models.CharField(max_length=150)
    passenger_age = models.PositiveIntegerField(null=True, blank=True)
    passenger_gender = models.CharField(max_length=20, blank=True)
    seat_fare = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["journey", "seat", "is_active"]),
        ]

    def __str__(self):
        return f"{self.booking.booking_reference} - Seat {self.seat.seat_number}"


class PaymentSimulation(models.Model):
    """Explicitly simulated payment record — never processes real money."""

    class Method(models.TextChoices):
        SIMULATED_UPI = "SIMULATED_UPI", "Simulated UPI"
        SIMULATED_CARD = "SIMULATED_CARD", "Simulated Card"
        SIMULATED_NETBANKING = "SIMULATED_NETBANKING", "Simulated NetBanking"

    class Status(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        SIMULATED_SUCCESS = "SIMULATED_SUCCESS", "Simulated Success"
        SIMULATED_FAILED = "SIMULATED_FAILED", "Simulated Failed"
        SIMULATED_REFUNDED = "SIMULATED_REFUNDED", "Simulated Refunded"

    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="payments")
    transaction_reference = models.CharField(max_length=64, unique=True, db_index=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=30, choices=Method.choices, default=Method.SIMULATED_UPI)
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.INITIATED)
    is_simulated = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False)
    note = models.CharField(
        max_length=255,
        default="Simulated payment only - no real money processed.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.transaction_reference} ({self.status})"


class BookingStatusHistory(models.Model):
    """Audit trail of booking state transitions."""

    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="status_history")
    previous_status = models.CharField(max_length=25, blank=True)
    new_status = models.CharField(max_length=25)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
