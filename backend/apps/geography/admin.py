from django.contrib import admin

from .models import Route, RouteDatasetImport, RouteStop, Stop


class RouteStopInline(admin.TabularInline):
    model = RouteStop
    extra = 0


@admin.register(Stop)
class StopAdmin(admin.ModelAdmin):
    list_display = ("name", "locality", "verified", "source")
    list_filter = ("verified", "locality")
    search_fields = ("name", "locality", "source")
    ordering = ("name",)
    readonly_fields = ("created_by",)


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("name", "source", "destination", "verified")
    list_filter = ("verified",)
    search_fields = ("name", "source__name", "destination__name")
    ordering = ("name",)
    inlines = (RouteStopInline,)
    readonly_fields = ("created_by",)


@admin.register(RouteStop)
class RouteStopAdmin(admin.ModelAdmin):
    list_display = ("route", "sequence", "stop")
    list_filter = ("route",)
    search_fields = ("route__name", "stop__name")
    ordering = ("route", "sequence")


@admin.register(RouteDatasetImport)
class RouteDatasetImportAdmin(admin.ModelAdmin):
    list_display = (
        "dataset_id", "source_snapshot_date", "location_count", "route_count",
        "route_stop_count", "geometry_count", "last_imported_at",
    )
    readonly_fields = (
        "dataset_id", "source_snapshot_date", "source_feed_version", "source_archive_sha256",
        "location_count", "route_count", "route_stop_count", "geometry_count", "last_imported_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
