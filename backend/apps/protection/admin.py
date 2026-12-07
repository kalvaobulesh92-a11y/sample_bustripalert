from django.contrib import admin

from .models import AlertEvent, PassengerResponse


@admin.register(AlertEvent)
class AlertEventAdmin(admin.ModelAdmin):
    list_display = ("booking", "stage", "channel", "status", "created_at")
    list_filter = ("channel", "status", "created_at")
    search_fields = ("booking__ticket_code", "stage")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    readonly_fields = ("booking", "stage", "channel", "status", "content", "created_at", "processed_at")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PassengerResponse)
class PassengerResponseAdmin(admin.ModelAdmin):
    list_display = ("booking", "action", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("booking__ticket_code", "booking__customer__username")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    readonly_fields = ("booking", "action", "created_at")

    def has_delete_permission(self, request, obj=None):
        return False
