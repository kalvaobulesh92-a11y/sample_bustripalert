from django.contrib import admin

from apps.geography.models import Stop
from .models import Journey, RTCFeed, RTCFeedImportAttempt, RTCService


@admin.register(Journey)
class JourneyAdmin(admin.ModelAdmin):
    list_display = (
        "id", "bus", "rtc_service", "route", "departure_time", "status",
        "journey_active", "route_verified", "demo_eligible",
    )
    list_filter = ("status", "departure_time", "demo_eligible", "bus", "route__verified")
    list_editable = ("demo_eligible",)
    search_fields = ("bus__registration_number", "bus__bus_name", "route__name")
    ordering = ("-departure_time",)
    date_hierarchy = "departure_time"
    readonly_fields = ("created_at",)

    @admin.display(boolean=True, description="Active journey")
    def journey_active(self, obj):
        return obj.status in (Journey.Status.SCHEDULED, Journey.Status.RUNNING)

    @admin.display(boolean=True, ordering="route__verified", description="Route verified")
    def route_verified(self, obj):
        return obj.route.verified


@admin.register(RTCFeed)
class RTCFeedAdmin(admin.ModelAdmin):
    list_display = (
        "provider", "source_type", "source_name", "version", "rights_confirmed",
        "is_active", "last_successful_update",
    )
    list_filter = ("provider", "source_type", "is_active", "rights_confirmed")
    readonly_fields = (
        "provider", "source_type", "source_name", "version", "source_url",
        "attribution", "license_name", "license_url", "data_as_of",
        "freshness_note", "rights_confirmed", "imported_at",
        "last_successful_update",
    )
    ordering = ("provider", "source_type", "-last_successful_update")

    def has_add_permission(self, request):
        return False


@admin.register(RTCFeedImportAttempt)
class RTCFeedImportAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "provider", "source_type", "source_name", "status",
        "record_count", "started_at", "completed_at",
    )
    list_filter = ("provider", "source_type", "status")
    search_fields = ("source_name", "source_url", "failure_reason")
    readonly_fields = (
        "provider", "source_type", "source_name", "source_url", "version",
        "status", "record_count", "failure_reason", "started_at", "completed_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RTCService)
class RTCServiceAdmin(admin.ModelAdmin):
    list_display = (
        "feed", "service_code", "service_name", "route", "is_verified", "is_active",
    )
    list_filter = ("feed__provider", "feed__source_type", "is_verified", "is_active")
    search_fields = ("service_code", "service_name", "external_trip_id", "route__name", "search_document")
    readonly_fields = (
        "feed", "service_code", "service_name", "external_route_id", "external_trip_id",
        "external_service_id", "route", "stop_times", "route_geometry", "service_calendar",
        "search_document",
    )
    fields = (
        "feed", "service_code", "service_name", "external_route_id", "external_trip_id",
        "external_service_id", "route", "stop_times", "route_geometry", "service_calendar",
        "search_document", "is_verified", "is_active",
    )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if obj.is_verified:
            obj.route.verified = True
            obj.route.save(update_fields=("verified",))
            Stop.objects.filter(pk__in=obj.route.route_stops.values("stop_id")).update(verified=True)
