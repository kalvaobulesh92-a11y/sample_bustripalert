from django.contrib import admin

from .models import Bus


@admin.register(Bus)
class BusAdmin(admin.ModelAdmin):
    list_display = ("registration_number", "bus_name", "operator", "capacity", "verified", "active", "demo_eligible")
    list_filter = ("verified", "active", "demo_eligible")
    list_editable = ("verified", "active", "demo_eligible")
    search_fields = ("registration_number", "bus_name", "fleet_name", "operator__username")
    ordering = ("registration_number",)
