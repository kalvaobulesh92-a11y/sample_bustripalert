from django.contrib import admin

from .models import GPSUpdate


@admin.register(GPSUpdate)
class GPSUpdateAdmin(admin.ModelAdmin):
    list_display = ("journey", "latitude", "longitude", "recorded_at", "received_at")
    list_filter = ("recorded_at",)
    search_fields = ("journey__bus__registration_number",)
    ordering = ("-recorded_at",)
    date_hierarchy = "recorded_at"
    readonly_fields = ("journey", "event_id", "latitude", "longitude", "recorded_at", "received_at")

    def has_delete_permission(self, request, obj=None):
        return False
