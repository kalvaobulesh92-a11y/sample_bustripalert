"""Operator, bus type, bus fleet, and seat layout models."""

import re
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class VerificationStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Verification"
    VERIFIED = "VERIFIED", "Verified"
    REJECTED = "REJECTED", "Rejected"
    SUSPENDED = "SUSPENDED", "Suspended"


class Operator(models.Model):
    """Bus fleet operator entity (private operators or RTC reference records)."""

    class OperatorType(models.TextChoices):
        PRIVATE = "PRIVATE", "Private Operator"
        APSRTC_REF = "APSRTC_REF", "APSRTC Reference"
        TGSRTC_REF = "TGSRTC_REF", "TGSRTC Reference"

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="operator_account",
    )
    company_name = models.CharField(max_length=150, unique=True)
    operator_type = models.CharField(
        max_length=20,
        choices=OperatorType.choices,
        default=OperatorType.PRIVATE,
        db_index=True,
    )
    license_number = models.CharField(max_length=80, blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
        db_index=True,
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_operators",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["company_name"]

    def __str__(self):
        return f"{self.company_name} ({self.verification_status})"


class BusType(models.Model):
    """Reusable bus category and layout template."""

    class SeatLayoutType(models.TextChoices):
        TWO_BY_TWO = "2+2", "2+2 Layout"
        TWO_BY_ONE = "2+1", "2+1 Layout"

    name = models.CharField(max_length=100, unique=True)
    seat_layout_type = models.CharField(
        max_length=10,
        choices=SeatLayoutType.choices,
        default=SeatLayoutType.TWO_BY_TWO,
    )
    has_ac = models.BooleanField(default=True)
    has_sleeper = models.BooleanField(default=False)
    description = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"{self.name} ({self.seat_layout_type})"


class Bus(models.Model):
    """Registered vehicle belonging to an operator."""

    operator = models.ForeignKey(Operator, on_delete=models.CASCADE, related_name="buses")
    bus_type = models.ForeignKey(BusType, on_delete=models.SET_NULL, null=True, blank=True, related_name="buses")
    bus_name = models.CharField(max_length=150, db_index=True)
    bus_number = models.CharField(max_length=40, unique=True, db_index=True)
    registration_number = models.CharField(max_length=40, unique=True, db_index=True)
    normalized_identifier = models.CharField(max_length=120, blank=True, db_index=True)
    seat_layout_type = models.CharField(
        max_length=10,
        choices=BusType.SeatLayoutType.choices,
        default=BusType.SeatLayoutType.TWO_BY_TWO,
    )
    total_seats = models.PositiveIntegerField()
    amenities = models.JSONField(default=list, blank=True)
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
        db_index=True,
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_buses",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Buses"
        ordering = ["bus_name", "bus_number"]

    def clean(self):
        if self.total_seats < 4 or self.total_seats > 80:
            raise ValidationError("Total seats must be between 4 and 80.")
        if self.seat_layout_type not in (BusType.SeatLayoutType.TWO_BY_TWO, BusType.SeatLayoutType.TWO_BY_ONE):
            raise ValidationError("Seat layout must be 2+2 or 2+1.")

    def save(self, *args, **kwargs):
        self.bus_number = self.bus_number.strip().upper()
        self.registration_number = self.registration_number.strip().upper()
        norm = re.sub(r"[^A-Z0-9]", "", f"{self.bus_number}{self.registration_number}{self.bus_name.upper()}")
        self.normalized_identifier = norm[:120]
        super().save(*args, **kwargs)

    def generate_seats(self, custom_seat_numbers=None):
        """Create Seat rows matching total_seats and seat_layout_type."""
        cols_per_row = 4 if self.seat_layout_type == BusType.SeatLayoutType.TWO_BY_TWO else 3
        col_labels = ["A", "B", "C", "D"] if cols_per_row == 4 else ["A", "B", "C"]
        seats_to_create = []
        if custom_seat_numbers:
            if len(custom_seat_numbers) != self.total_seats:
                raise ValidationError("Number of seat labels must match total_seats.")
            if len(set(custom_seat_numbers)) != len(custom_seat_numbers):
                raise ValidationError("Duplicate seat numbers are not allowed.")
            labels = custom_seat_numbers
        else:
            labels = []
            for idx in range(self.total_seats):
                row_num = (idx // cols_per_row) + 1
                col_idx = idx % cols_per_row
                labels.append(f"{row_num}{col_labels[col_idx]}")

        for idx, label in enumerate(labels):
            row_num = (idx // cols_per_row) + 1
            col_pos = (idx % cols_per_row) + 1
            is_window = col_pos == 1 or col_pos == cols_per_row
            seats_to_create.append(
                Seat(
                    bus=self,
                    seat_number=label.strip().upper(),
                    row_number=row_num,
                    column_position=col_pos,
                    seat_type=Seat.SeatType.WINDOW if is_window else Seat.SeatType.AISLE,
                )
            )
        self.seats.all().delete()
        Seat.objects.bulk_create(seats_to_create)

    def __str__(self):
        return f"{self.bus_name} [{self.registration_number}]"


class Seat(models.Model):
    """Individual seat inside a bus layout."""

    class Deck(models.TextChoices):
        LOWER = "LOWER", "Lower Deck"
        UPPER = "UPPER", "Upper Deck"

    class SeatType(models.TextChoices):
        WINDOW = "WINDOW", "Window"
        AISLE = "AISLE", "Aisle"
        SLEEPER = "SLEEPER", "Sleeper"

    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="seats")
    seat_number = models.CharField(max_length=12)
    row_number = models.PositiveIntegerField(default=1)
    column_position = models.PositiveIntegerField(default=1)
    deck = models.CharField(max_length=10, choices=Deck.choices, default=Deck.LOWER)
    seat_type = models.CharField(max_length=12, choices=SeatType.choices, default=SeatType.WINDOW)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["row_number", "column_position", "seat_number"]
        constraints = [
            models.UniqueConstraint(fields=["bus", "seat_number"], name="uniq_seat_per_bus"),
        ]

    def __str__(self):
        return f"{self.bus.bus_number} - {self.seat_number}"
