from django.conf import settings
from django.db import models

from apps.bookings.models import Booking


class SupportTicket(models.Model):
    class Category(models.TextChoices):
        MISSED_BUS = "missed_bus", "Missed bus assistance"
        BOOKING = "booking", "Booking"
        PAYMENT = "payment", "Payment"
        GPS = "gps", "Tracking or GPS"
        ALERT = "alert", "Journey alert"
        COMPLAINT = "complaint", "Complaint"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="support_tickets", on_delete=models.PROTECT)
    booking = models.ForeignKey(Booking, related_name="support_tickets", null=True, blank=True, on_delete=models.PROTECT)
    category = models.CharField(max_length=16, choices=Category.choices)
    subject = models.CharField(max_length=160)
    description = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolution = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("customer", "status")),
            models.Index(fields=("category", "status")),
        ]

    def __str__(self):
        return f"{self.subject} — {self.get_status_display()}"
