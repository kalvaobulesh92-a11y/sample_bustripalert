from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("ticket_code", "customer", "journey", "seat_number", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("ticket_code", "customer__username", "journey__bus__registration_number")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    readonly_fields = ("customer", "journey", "seat_number", "ticket_code", "created_at")
